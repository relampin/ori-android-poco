"""Exercise the ARM64 D3D argument bridge in isolation with fake COM objects."""
from pathlib import Path
from tempfile import TemporaryDirectory
from subprocess import run
import re,struct
import lief
from unicorn import Uc, UcError, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_BLOCK
from unicorn.arm64_const import UC_ARM64_REG_LR,UC_ARM64_REG_SP,UC_ARM64_REG_X0,UC_ARM64_REG_X1,UC_ARM64_REG_X2,UC_ARM64_REG_X3
root=Path(__file__).resolve().parents[1]
src=root/'android'
clang=root/'.local/android-ndk-r27d/toolchains/llvm/prebuilt/windows-x86_64/bin/clang.exe'
table=(root/'build/dx-android/gen/dx_methods.inc').read_text(encoding='utf8')
header=(src/'guest_dx.h').read_text(encoding='utf8')
before=r'''
#include "boot.h"
#include "scene.h"
#include <string.h>
typedef struct {uint64_t a[16], rax, fn; struct {uint32_t u[4];}xmm[4];} CPU;
#define G(ptr) ((uint64_t)(uintptr_t)(ptr))
#define A0 (c->a[0])
#define A1 (c->a[1])
#define A2 (c->a[2])
#define A3 (c->a[3])
#define AN(k) (c->a[k])
#define RET(v) c->rax=(v)
#define rd16(a) (*(uint16_t*)(a))
#define rd8(a) (*(uint8_t*)(a))
#define rd32(a) (*(uint32_t*)(a))
#define rd64(a) (*(uint64_t*)(a))
#define wr32(a,v) (*(uint32_t*)(a)=(v))
#define wr64(a,v) (*(uint64_t*)(a)=(v))
const unsigned char *scene_inputs[SCENE_COUNT];
uint64_t scene_queries[SCENE_WORDS];
__attribute__((noinline)) _Noreturn void boot_stop(unsigned code,const char *detail,uint64_t at,uint64_t extra){asm volatile(""::"r"(code):"memory");__builtin_trap();}
void *memset(void *p,int c,size_t n){volatile char *d=p;while(n--)*d++=c;return p;}
'''
after=r'''
__attribute__((noinline)) uint32_t native_dx(unsigned kind,unsigned slot,void *p,const uint64_t *a,void **out){
    asm volatile(""::"r"(a):"memory");return 17;
}
void invoke(CPU *c,uint64_t addr){guest_graphics(c,addr);}
'''
def simulate(h,nulls=False):
    with TemporaryDirectory() as tmp:
        out=Path(tmp)/'bridge'
        run([clang,'--target=aarch64-linux-android28','-O2','-fPIC','-ffreestanding','-fno-stack-protector',
            '-static','-nostdlib','-Wl,-e,invoke','-Wl,--image-base=0x4000000','-I',src,'-x','c','-','-o',out],
            input=before+h.replace('#pragma once','')+after,text=True,check=True)
        elf=lief.parse(str(out))
        def addr(n):return elf.get_symbol(n).value
        uc=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
        uc.mem_map(0x4000000,0x800000)
        for seg in elf.segments:
            if seg.type==lief.ELF.Segment.TYPE.LOAD:uc.mem_write(seg.virtual_address,bytes(seg.content))
        base,stop=0x1000000,0x10f0000
        uc.mem_map(base,0x100000)
        objs=addr('guest_objects')
        uc.mem_write(addr('allow_guest_dx'),struct.pack('<I',1))
        uc.mem_write(objs+24,struct.pack('<QIIQ',0,19,1,0xabcd))
        uc.mem_write(base+512,struct.pack('<2Q',objs+24,0))
        invoke,native=addr('invoke'),addr('native_dx')
        result={}
        def trace(uc,pc,size,_):
            nonlocal ops,captured
            if pc==native:
                assert not captured
                assert uc.reg_read(UC_ARM64_REG_X0)==k and uc.reg_read(UC_ARM64_REG_X1)==s
                assert uc.reg_read(UC_ARM64_REG_X2)==0xf00d
                p=uc.reg_read(UC_ARM64_REG_X3)
                captured=list(struct.unpack('<16Q',uc.mem_read(p,128)))
                if arr:assert struct.unpack('<2Q',uc.mem_read(captured[arr],16))==(0xabcd,0)
            elif not captured:ops+=size//4
        uc.hook_add(UC_HOOK_BLOCK,trace)
        # Check the mask invariant for every interface, including texture and view methods.
        for params in re.findall(r'\[\d+\]\[\d+\]=\{"\w+",([\d,]+)\}',table):
            argc,out,res,arr,count,xmm,mask=map(int,params.split(','))
            assert 0<=argc<16 and not mask&1 and not mask>>(argc+1)
            assert not xmm&~14 and not xmm>>(argc+1)
        for row in re.finditer(r'\[(5|4|6|7)\]\[(\d+)\]=\{"(\w+)",([\d,]+)\}',table):
            k,s,name,params=row.groups()
            k,s=int(k),int(s)
            argc,out,res,arr,count,xmm,mask=map(int,params.split(','))
            uc.mem_write(objs,struct.pack('<QIIQ',0,k,1,0xf00d))
            a=[objs]+[i+100 for i in range(1,16)]
            if out:a[out]=base+1024
            if arr:a[arr],a[count]=base+512,2
            for i in range(1,argc+1):
                if mask&(1<<i):a[i]=0 if nulls else objs+24
            uc.mem_write(base,struct.pack('<18Q16I',*a,0,0,*range(200,216)))
            uc.reg_write(UC_ARM64_REG_SP,stop-1024)
            uc.reg_write(UC_ARM64_REG_LR,stop)
            uc.reg_write(UC_ARM64_REG_X0,base)
            uc.reg_write(UC_ARM64_REG_X1,0x7fd000000000+k*4096+16*s)
            captured=[]
            ops=0
            uc.emu_start(invoke,stop,count=5000)
            assert captured and struct.unpack('<Q',uc.mem_read(base+128,8))[0]==17, name
            for i in range(1,argc+1):
                if i==arr or i==out:continue
                want=(0 if nulls else 0xabcd) if mask&(1<<i) else 200+4*i if xmm&(1<<i) else a[i]
                assert captured[i]==want,(name,i,captured[i],want)
            result[k,s,name]=ops
        assert len(result)>200
        # Deliberately misalign the IASetInputLayout object. The bridge must reject it
        # before native dispatch. boot_stop uses a trap in this fixture.
        k,s=5,17
        uc.mem_write(objs,struct.pack('<QIIQ',0,k,1,0xf00d))
        uc.mem_write(base,struct.pack('<2Q',objs,objs+25))
        uc.reg_write(UC_ARM64_REG_SP,stop-1024)
        uc.reg_write(UC_ARM64_REG_LR,stop)
        uc.reg_write(UC_ARM64_REG_X0,base)
        uc.reg_write(UC_ARM64_REG_X1,0x7fd000000000+k*4096+16*s)
        captured=[]
        try:
            uc.emu_start(invoke,stop,count=5000)
        except UcError:
            assert not captured and uc.reg_read(UC_ARM64_REG_X0)==6
        else:
            raise AssertionError("Invalid object accepted")
        return result

if __name__=='__main__':
    ops=simulate(header)
    assert set(ops)==set(simulate(header,nulls=True))
    print(f"{len(ops)} ARM64 methods passed including nullable objects, arrays, and invalid handle rejection")
    print("Instruction count up to the mock D3D entry, one non-null call per method",sum(ops.values()))
