"""Run the actual ARM64 scan and compare full memory and guest state."""
from pathlib import Path
from random import Random
import struct
import sys
import subprocess
from tempfile import TemporaryDirectory

import lief
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM,UC_HOOK_CODE,UC_HOOK_MEM_READ
from unicorn.arm64_const import UC_ARM64_REG_LR,UC_ARM64_REG_SP,UC_ARM64_REG_X0,UC_ARM64_REG_PC,UC_CPU_ARM64_MAX
from boot import FLAGS,SRC,GAME,MODULES
from mobile_unity import digest
from mobile_scan import build,NAME,FAST,BASE

STUB="""
#include "managed/logic_trial.h"
#include "managed/scheduler.h"
unsigned ori_logic_active,deny;
ScanCounts ori_scan_counts;
int ori_guest_range(uintptr_t p,size_t n,int write){
    return !write && !deny && n<=0x60000 && p-0x2010000<=0x60000-n;
}
"""
state,buf,stack,end=0x2000000,0x2010000,0x2060000,0x2080000
with TemporaryDirectory() as tmp:
    path=Path(tmp)/"scan"
    skip="--skip-misses" in sys.argv
    ordered="--ordered" in sys.argv
    scan=build(scratch=Path(tmp),skip_misses=skip,ordered=ordered,peel="--peel" in sys.argv)
    subprocess.run([*FLAGS,"-I",SRC,"-static","-nostdlib","-Wl,--gc-sections",
                    "-Wl,-e,"+NAME,"-Wl,--image-base=0x4000000",scan,
                    "-x","c","-","-o",path],input=STUB,text=True,check=True)
    elf=lief.parse(str(path))
    wide="ori_wide_"+NAME
    linked="--wide" in sys.argv
    def sym(k):return address if k==wide else elf.get_symbol(k).value
    u=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
    if linked:
        from test_mobile_wide import library
        u.ctl_set_cpu_model(UC_CPU_ARM64_MAX)
        with library() as (data,sec,symbols):
            address,nbytes=symbols[wide]
            off=address+sec[b".text"][4]-sec[b".text"][3]
            page=address&~4095
            u.mem_map(page,(address-page+nbytes+4095)&~4095)
            u.mem_write(address,data[off:off+nbytes])
            # The linked SIMD loop uses constants from the library, at
            # different PC-relative offsets than the standalone object.
            v,pos,size=sec[b".rodata"][3:6]
            page=v&~4095
            u.mem_map(page,(v-page+size+4095)&~4095)
            u.mem_write(v,data[pos:pos+size])
    u.mem_map(0x4000000,0x400000)
    u.mem_map(state,0x90000)
    u.mem_map(0x161230000,0x20000)
    for seg in elf.segments:
        if seg.type==lief.ELF.Segment.TYPE.LOAD:
            u.mem_write(seg.virtual_address,bytes(seg.content))
    # The synthetic sentinel 32 used to hide hits at index 32. Check all
    # three constant vectors against the exact local image used for the port.
    filename,sha,guest_base,_=MODULES["unityplayer"]
    assert digest(GAME/filename)==sha
    pe=lief.parse(str(GAME/filename))
    for a,v in ((0x16123c9a0,(4,)*4),(0x16123ccd0,(0xffffffff,)*4),(0x16124f9e0,(0,1,2,3))):
        raw=bytes(pe.get_content_from_virtual_address(a-guest_base,16))
        assert raw==struct.pack("<4I",*v)
        u.mem_write(a,raw)
    rng=Random(323)
    memory=rng.randbytes(0x41000)
    regs,local=rng.randbytes(4096),rng.randbytes(4096)
    seen=[]
    def enter(uc,address,size,name):seen.append(name)
    for symbol in ((BASE,FAST,wide) if linked else (BASE,FAST)):
        u.hook_add(UC_HOOK_CODE,enter,symbol,sym(symbol),sym(symbol))

    def run(entry,mask,deny):
        u.mem_write(state,regs)
        u.mem_write(stack-2048,local)
        u.mem_write(base,data)
        for i,x in ((1,base),(2,index),(4,stack),(8,n),(9,needle)):
            u.mem_write(state+8*i,struct.pack("<Q",x))
        u.mem_write(sym("ori_logic_active"),struct.pack("<I",mask))
        u.mem_write(sym("deny"),struct.pack("<I",deny))
        u.mem_write(sym("ori_scan_counts"),bytes(24))
        for reg,x in ((UC_ARM64_REG_X0,state),(UC_ARM64_REG_SP,end+8192),(UC_ARM64_REG_LR,end)):
            u.reg_write(reg,x)
        seen.clear()
        u.emu_start(sym(entry),end,count=2000000)
        assert u.reg_read(UC_ARM64_REG_PC)==end
        eligible=bool(mask&768) and not deny and 32<=n<=65536 and base!=stack-144
        fast=bool(mask&256) and eligible
        assert seen==[wide if entry==wide else FAST if fast else BASE]
        assert struct.unpack("<3Q",u.mem_read(sym("ori_scan_counts"),24))==(
            int(bool(mask&512)),int(bool(mask&512) and eligible),int(fast))
        return (u.mem_read(state,4096),u.mem_read(stack-2048,4096),u.mem_read(base,len(data)))

    # Compare dynamic instruction counts, including dispatch and bounds
    # checks. These counts are not durations on actual Android hardware.
    def measure(mask):
        u.ctl_flush_tb()
        counts=[0,0]
        def step(uc,pc,size,ctx):
            counts[0]+=1
            op=int.from_bytes(uc.mem_read(pc,size),"little")
            counts[1]+=int(op&0xfffff0ff==0xd50330bf)
        handle=u.hook_add(UC_HOOK_CODE,step)
        try:run(NAME,mask,0)
        finally:
            u.hook_del(handle)
            u.ctl_flush_tb()
        return counts
    cases=0
    for n in (0,1,2,3,4,7,15,31,32,33,63,64,65,95,127,128,129,1024,65536,65537):
        for base in ([buf+16] if n>=65536 else [buf+16,buf+17,buf+20,buf+31]+([stack-144] if n==32 else [])):
            for index in (0,3):
                for hit in (-1,0,n//2,n-1):
                    needle=0x45678123
                    data=bytearray(memory[:(n+index+8)*4])
                    if hit>=0:struct.pack_into("<I",data,(index+hit)*4,needle)
                    data=bytes(data)
                    ref=run(BASE,0,0)
                    if linked:
                        assert run(wide,0,0)==ref,(wide,n,base,index,hit)
                        cases+=1
                    for mask,deny in ((0,0),(16,0),(64,0),(256,0),(512,0),(768,0),(768,1)):
                        assert run(NAME,mask,deny)==ref,(n,base,index,hit,mask,deny)
                        cases+=1
    if linked:print(cases//8,'comparisons with the linked task-0 variant')
    print(cases,"ARM64 comparisons of scan dispatch, bytes, stack and guest registers passed")
    if skip:
        checked=0
        for n in (64,65,95,96,97,160):
            for base in (buf+16,buf+17):
                for hit in range(n):
                    index=3
                    needle=0xffffffff if hit%2 else 0
                    data=bytearray(memory[:(n+index+8)*4])
                    for where in {hit,min(n-1,hit+1),min(n-1,hit+4)}:
                        struct.pack_into("<I",data,(index+where)*4,needle)
                    data=bytes(data)
                    assert run(BASE,0,0)==run(NAME,256,0),(n,base,hit)
                    checked+=1
        print(checked,"multiple-hit and tail comparisons passed")
    base,index,needle=buf+20,0,0x45678123
    if ordered:
        traces=[]
        def read_array(uc,kind,address,size,value,ctx):
            traces.append((address,size))
        handle=u.hook_add(UC_HOOK_MEM_READ,read_array,begin=buf,end=buf+0x5000)
        u.ctl_flush_tb()
        for base in (buf+16,buf+17,buf+20,buf+31):
            for n in (32,64,127,128,1024):
                for hit in (-1,0,n//2,n-1):
                    data=bytearray(memory[:4*n])
                    if hit>=0:struct.pack_into("<I",data,4*hit,needle)
                    data=bytes(data)
                    traces.clear()
                    run(BASE,0,0)
                    before=traces.copy()
                    traces.clear()
                    run(NAME,256,0)
                    assert traces==before and traces,(base,n,hit,len(before),len(traces),before[:16],traces[:16])
        u.hook_del(handle)
        print("80 ordered array read traces matched")
        base=buf+20
    for n in (32,128,1024,4096):
        data=memory[:4*n]
        assert run(NAME,0,0)==run(NAME,256,0)
        print("private scan",n,"items [instructions, DMB]",measure(0),measure(256))
    for base in (buf+16,buf+20):
        n=1024
        for hit in (0,31,32,511,1023):
            data=bytearray(memory[:4*n])
            struct.pack_into("<I",data,4*hit,needle)
            data=bytes(data)
            assert run(BASE,0,0)==run(NAME,256,0)
            print("offset",base-buf,"hit",hit,measure(0),measure(256))
