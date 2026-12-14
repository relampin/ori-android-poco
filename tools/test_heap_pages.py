"""Run the real ARM64 heap with synthetic data and a simulated Android discard."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

import lief
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_PC, UC_ARM64_REG_SP, UC_ARM64_REG_X0

from build import CC, OUT, ROOT


FIXTURE = r"""
#define boot_stop test_stop
#include "android/boot.c"
_Noreturn void test_stop(unsigned c,const char *s,uint64_t a,uint64_t b){__builtin_trap();}
static size_t page, written, dropped, copied;
static int fail;
long sysconf(int name){return page;}
void *memcpy(void *p,const void *q,size_t n){
    copied+=n;
    for(size_t i=0;i<n;i++) ((unsigned char *)p)[i]=((const unsigned char *)q)[i];
    return p;
}
void *memset(void *p,int v,size_t n){
    written+=n;
    for(size_t i=0;i<n;i++) ((unsigned char *)p)[i]=v;
    return p;
}
int madvise(void *p,size_t n,int advice){
    if(fail)return -1;
    if(G(p)%page || n%page || !n)__builtin_trap();
    dropped+=n;
    for(size_t i=0;i<n;i++) ((unsigned char *)p)[i]=0;
    return 0;
}
static uint8_t *resize(uint8_t *p,size_t n,unsigned flags){
    CPU *c=&state.cpu;
    A0=G(heap_base); A1=flags; A2=G(p); A3=n;
    I_kernel32_dll_HeapReAlloc(c);
    return PTR(c->rax);
}
static void exercise_resize(void){
    const size_t old=131071,large=262144,small=65536;
    uint8_t *p=PTR(allocate(NULL,old));
    for(size_t i=0;i<=old;i++)p[i]=0xaa;
    size_t start=state.used;
    written=copied=dropped=0;
    if(resize(p,large,8)!=p || copied || written!=1)__builtin_trap();
    if(state.used-start!=large-old-1 || block(G(p))->size!=large)__builtin_trap();
    for(size_t i=0;i<large;i++)if(p[i]!=(i<old?0xaa:0))__builtin_trap();
    if(resize(p,UINT64_MAX,16) || block(G(p))->size!=large)__builtin_trap();
    uint8_t *guard=PTR(allocate(NULL,16));
    *guard=0xcc;
    start=state.used;
    if(resize(p,small-1,8)!=p || (!fail && !dropped))__builtin_trap();
    if(resize(p,small,24)!=p || p[small-1] || resize(p,small+1,24))__builtin_trap();
    const size_t tail=large-small-sizeof(Block);
    written=0;
    uint8_t *q=resize(p,tail,8);
    if(q!=p+small+sizeof(Block) || copied!=small || state.used!=start)__builtin_trap();
    if(written!=(fail?tail-small:0) || block(G(p)) || *guard!=0xcc)__builtin_trap();
    for(size_t i=0;i<tail;i++)if(q[i]!=(i<small-1?0xaa:0))__builtin_trap();
    if(resize(q,0,8)!=q || block(G(q))->size || resize(q,16,24)!=q)__builtin_trap();
    for(size_t i=0;i<16;i++)if(q[i])__builtin_trap();
    // Reuse the freed 64 KiB slot through the small-block branch.
    for(size_t i=0;i<16;i++)q[i]=0x2a;
    written=copied=0;
    if(resize(q,small,8)!=p || copied!=16 || written!=small-16)__builtin_trap();
    for(size_t i=0;i<small;i++)if(p[i]!=(i<16?0x2a:0))__builtin_trap();
    if(*guard!=0xcc || block(G(q)) || allocate(NULL,16)!=G(q))__builtin_trap();
}
uint64_t exercise(unsigned page_size,unsigned failure,unsigned offset){
    page=page_size;fail=failure;written=dropped=0;
    host_arena=(unsigned char *)0x80000000;
    large_free=NULL;
    free_bins[4096]=NULL;
    state.used=offset;
    const unsigned n=65537,capacity=65552;
    uint8_t *a=PTR(allocate(NULL,n));
    uint8_t *b=PTR(allocate(NULL,n+32));
    uint8_t *c=PTR(allocate(NULL,16));
    for(size_t i=0;i<capacity;i++) a[i]=0x55;
    c[0]=0xcc;
    release_block(block(G(a)));
    release_block(block(G(b)));
    if(block(G(a)) || block(G(b)))__builtin_trap();
    if(allocate(NULL,capacity)!=G(a) || allocate(NULL,n+32)!=G(b))__builtin_trap();
    if(!block(G(c)) || c[0]!=0xcc || large_free)__builtin_trap();
    for(size_t i=0;i<capacity;i++) if(a[i])__builtin_trap();
    const size_t requested=capacity+n+32;
    if(fail ? (dropped || written!=requested) : (!dropped || written>=4*page))__builtin_trap();
    size_t result=written;
    exercise_resize();
    return result;
}
"""


def test_heap():
    with TemporaryDirectory() as temp:
        source, binary = Path(temp)/"fixture.c", Path(temp)/"fixture"
        source.write_text(FIXTURE, encoding="ascii")
        subprocess.run([*CC, "-DLOAD_UNITY", "-DPOCO_SCENE", "-ffreestanding",
                        "-fno-stack-protector", "-static", "-nostdlib", "-Wl,--gc-sections,-e,exercise",
                        "-I", ROOT, "-I", OUT/"coverage/unity", "-I", OUT/"dx-android/gen",
                        source, ROOT/"android/host.c", "-o", binary], check=True)
        elf = lief.parse(str(binary))
        cpu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        for seg in elf.segments:
            if seg.type != lief.ELF.Segment.TYPE.LOAD:
                continue
            lo = seg.virtual_address & ~4095
            hi = (seg.virtual_address + seg.virtual_size + 4095) & ~4095
            cpu.mem_map(lo, hi-lo)
            cpu.mem_write(seg.virtual_address, bytes(seg.content))
        cpu.mem_map(0x80000000, 0x100000)
        end = 0x800ffff0
        for page in (4096, 16384):
            for failure in (1, 0):
                sizes = []
                for offset in (0, page-32, page-16, 128):
                    cpu.mem_write(0x80000000, bytes(0x100000))
                    cpu.reg_write(UC_ARM64_REG_SP, end)
                    cpu.reg_write(UC_ARM64_REG_LR, end)
                    for i, value in enumerate((page, failure, offset)):
                        cpu.reg_write(UC_ARM64_REG_X0+i, value)
                    cpu.emu_start(elf.entrypoint, end, count=16_000_000)
                    assert cpu.reg_read(UC_ARM64_REG_PC) == end
                    sizes.append(cpu.reg_read(UC_ARM64_REG_X0))
                print("Page", page, "discard", not failure, "explicit zero-fill bytes", sizes)
        print("HeapReAlloc growth, shrink, guard, zero-fill, forced move and in-place checks passed")


if __name__ == "__main__":
    test_heap()
