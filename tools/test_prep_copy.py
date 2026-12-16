"""Execute reference and prepared render copies as ARM64, using private test buffers."""
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import struct
import subprocess
import lief
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_LR,UC_ARM64_REG_SP,UC_ARM64_REG_PC,UC_ARM64_REG_X0,UC_CPU_ARM64_MAX
from mobile_rcpc import NAME,fragment,prepared,source,FLAGS,SRC,opts

# The runtime gate assumes this generated DXVK bridge layout.
methods=(SRC.parent/"build/dx-android/gen/dx_methods.inc").read_text(encoding="utf8")
for kind in (4,6):
    assert f'[{kind}][3]={{"CreateBuffer",3,3,20,0,0,0,0}}' in methods
    assert f'[{kind+1}][14]={{"Map",5,0,0,0,0,0,2}}' in methods
    assert f'[{kind+1}][15]={{"Unmap",2,0,0,0,0,0,2}}' in methods

HARNESS="""
#include "imports.h"
#include "managed/prep_copy.h"
unsigned ori_logic_mask,ori_logic_fast,ori_logic_active;
PrepCounts ori_prep_counts;
PrepMap ori_prep_map;
unsigned deny;
int ori_guest_range(uintptr_t p,size_t n,int write){
    return !(deny & (1u<<write)) && n<=196608 && p-0x1010000<=196608-n;
}
void bad_jump(CPU *c,uint64_t d,uint64_t s){__builtin_trap();}
void *memmove(void *d,const void *s,size_t n){
    volatile unsigned char *dst=d;
    const volatile unsigned char *src=s;
    if ((uintptr_t)d<(uintptr_t)s)for(size_t i=0;i<n;i++)dst[i]=src[i];
    else while(n){--n;dst[n]=src[n];}
    return d;
}
void *memcpy(void *d,const void *s,size_t n){return memmove(d,s,n);}
"""
with TemporaryDirectory() as tmp:
    path=Path(tmp)/"render-copy"
    subprocess.run([*FLAGS,*opts,"-march=armv8-a+rcpc","-I",SRC,"-I",source,"-static","-nostdlib",
                    "-fno-builtin-memmove","-Wl,-e,reference","-Wl,--image-base=0x4000000",
                    "-x","c","-","-o",path],input=HARNESS+fragment().replace(NAME,"reference")+
                    prepared(),text=True,check=True)
    elf=lief.parse(str(path))
    u=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
    u.ctl_set_cpu_model(UC_CPU_ARM64_MAX)
    u.mem_map(0x4000000,0x800000)
    for seg in elf.segments:
        if seg.type==lief.ELF.Segment.TYPE.LOAD:u.mem_write(seg.virtual_address,bytes(seg.content))
    state,buf,end=0x1000000,0x1010000,0x13f0000
    u.mem_map(state,0x400000)
    for page in (0x161561000,0x161708000):u.mem_map(page,4096)
    rng=Random(245)
    data=rng.randbytes(32768)
    regs=rng.randbytes(4096)
    def sym(name):return elf.get_symbol(name).value
    def run(name,d,s,n,mask,deny,mapping=(0,0)):
        u.mem_write(buf,data)
        u.mem_write(state,regs)
        for i,x in ((1,buf+d),(2,buf+s),(4,end-4096),(8,n)):
            u.mem_write(state+8*i,struct.pack("<Q",x))
        u.mem_write(sym("deny"),struct.pack("<I",deny))
        u.mem_write(sym("ori_logic_active"),struct.pack("<I",mask))
        u.mem_write(sym("ori_prep_counts"),bytes(72))
        u.mem_write(sym("ori_prep_map"),struct.pack("<QQ",*mapping))
        for reg,x in ((UC_ARM64_REG_X0,state),(UC_ARM64_REG_LR,end),(UC_ARM64_REG_SP,end-32)):
            u.reg_write(reg,x)
        u.emu_start(sym(name),end,count=300000 if n<=8192 else 3000000)
        assert u.reg_read(UC_ARM64_REG_PC)==end
        return u.mem_read(buf,len(data)),u.mem_read(state,len(regs)),struct.unpack("<9Q",u.mem_read(sym("ori_prep_counts"),72))
    total=active=0
    for threshold in (0,16384):
        u.mem_write(0x161561788,struct.pack("<Q",threshold))
        for n in (17,32,33,127,128,129,240,255,256,271,272,273,287,288,384,399,400,512,1024,1536,4097,5152,8192):
            pairs=[(16384+i,1024+((i*3)%16)) for i in range(16)]+[
                (1024,16384),(1024,1024),(1023,1032),(1032,1023),(1024,1024+n-1),
                (1024+n-1,1024),(1024,1024+n),(32768-n,0),(0,32768-n)]
            for d,s in pairs:
                ref=run("reference",d,s,n,0,0)
                assert ref[0]==data[:d]+data[s:s+n]+data[d+n:]
                if d==16384:
                    for offset,size,deny,ok in [(0,n,2,True),(-1,n+1,2,True),(1,n,2,False),
                                                (0,n-1,2,False),(0,n,3,False)]:
                        a,b,c=run("ori_prep_copy",d,s,n,48,deny,(buf+d+offset,size))
                        assert (a,b)==ref[:2]
                        assert c[7]==c[8]==int(ok and n>=272),(n,offset,size,c)
                        active+=c[7]
                        total+=1
                for mask,deny in [(48,0),(16,0)]+([(32,0),(48,1),(48,2)] if d==16384 else []):
                    a,b,c=run("ori_prep_copy",d,s,n,mask,deny)
                    assert (a,b)==ref[:2],(threshold,n,d,s,mask,deny)
                    expect=(not deny and abs(d-s)>=n and n>=272+(-d%16) and bool(mask&16))
                    assert bool(c[7])==expect,(n,d,s,c,mask,deny)
                    if not mask&32:assert not any(c[:7])
                    if mask&32 and expect:assert c[4]>0 and c[4]%128==0 and c[4]<=n-144
                    total+=1
                    active+=expect
    print("ARM64 copies checked",total,"fast path",active)
    # Exercise the exact upper bound and its neighbors on wholly disjoint
    # buffers. Use a larger instruction budget for the bytewise test libc.
    data=rng.randbytes(196608)
    capacity=0
    for threshold in (0,131072):
        u.mem_write(0x161561788,struct.pack("<Q",threshold))
        for n in (65535,65536,65537):
            for d in (98304,98305):
                ref=run("reference",d,3,n,0,0)
                assert ref[0]==data[:d]+data[3:3+n]+data[d+n:]
                for deny in (0,2):
                    mapping=(buf+d,n) if deny else (0,0)
                    a,b,c=run("ori_prep_copy",d,3,n,48,deny,mapping)
                    assert (a,b)==ref[:2]
                    assert c[7]==int(n<=65536)
                    assert c[8]==int(deny==2 and n<=65536)
                    capacity+=1
    print("ARM64 capacity cases",capacity)
