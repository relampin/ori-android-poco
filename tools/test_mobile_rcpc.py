"""Compare guest state and entire buffers for original and optimized ARM64 copies."""
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import struct
import subprocess
import lief
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_SP, UC_ARM64_REG_PC, UC_ARM64_REG_X0
from boot import FLAGS, SRC
from hot_unity import source, opts
from mobile_rcpc import NAME as SYMBOL,fragment,instructions
from unicorn.arm64_const import UC_CPU_ARM64_MAX

original = fragment()
variant = '__attribute__((target("rcpc"))) '+original

# Supply a plain byte-loop memmove in the test ELF. Android uses libc.
harness = """
#include "imports.h"
void bad_jump(CPU *c,uint64_t dst,uint64_t src){ __builtin_trap(); }
unsigned moves;
__attribute__((noinline)) void *memmove(void *dst, const void *src, size_t n) {
    volatile unsigned char *d=dst;
    const volatile unsigned char *s=src;
    ++moves;
    if ((uintptr_t)d < (uintptr_t)s) {
        for (size_t i=0;i<n;i++) d[i]=s[i];
    } else while(n){ --n; d[n]=s[n]; }
    return dst;
}
"""
with TemporaryDirectory() as tmp:
    path = Path(tmp)/"compare"
    subprocess.run([*FLAGS,*opts,"-I",SRC,"-I",source,"-static","-nostdlib","-fno-builtin-memmove",
                    "-Wl,-e,reference","-Wl,--image-base=0x4000000","-x","c","-","-o",path],
                   input=harness+original.replace(SYMBOL,"reference")+variant,
                   text=True,check=True)
    assert sum("ldapr" in line for line in instructions(path,SYMBOL))==119
    assert not any("ldapr" in line for line in instructions(path,"reference"))
    elf = lief.parse(str(path))
    cpu = Uc(UC_ARCH_ARM64,UC_MODE_ARM)
    cpu.ctl_set_cpu_model(UC_CPU_ARM64_MAX)
    cpu.mem_map(0x4000000,0x800000)
    for seg in elf.segments:
        if seg.type==lief.ELF.Segment.TYPE.LOAD:
            cpu.mem_write(seg.virtual_address,bytes(seg.content))
    state, buf, stop = 0x1000000,0x1010000,0x13f0000
    cpu.mem_map(state,0x400000)
    for page in (0x161561000,0x161708000):
        cpu.mem_map(page,4096)
    rng = Random(42)
    data = rng.randbytes(32768)
    registers = rng.randbytes(4096)
    moves = elf.get_symbol("moves").value
    def run(symbol, dst, src, n):
        cpu.mem_write(buf,data)
        cpu.mem_write(state,registers)
        for idx,value in ((1,buf+dst),(2,buf+src),(4,stop-4096),(8,n)):
            cpu.mem_write(state+8*idx,struct.pack("<Q",value))
        cpu.mem_write(moves,bytes(4))
        for reg,x in ((UC_ARM64_REG_X0,state),(UC_ARM64_REG_LR,stop),(UC_ARM64_REG_SP,stop-32)):
            cpu.reg_write(reg,x)
        cpu.emu_start(elf.get_symbol(symbol).value,stop,count=200000)
        assert cpu.reg_read(UC_ARM64_REG_PC)==stop
        return cpu.mem_read(buf,len(data)),cpu.mem_read(state,len(registers)),cpu.mem_read(moves,4)
    total = 0
    for threshold in (0,16384):
        cpu.mem_write(0x161561788,struct.pack("<Q",threshold))
        for n in (17,32,33,128,129,255,256,383,399,400,401,415,416,417,511,512,513,1024,4097,8192):
            for dst,src in [(16384+i,1024+((i*3)%16)) for i in range(16)]+[
                    (1024,16384),(1023,16389),(1024,1024),(1024,1031),(1031,1024),
                    (1024,1024+n-1),(1024+n-1,1024),(1024,1024+n)]:
                ref = run("reference",dst,src,n)
                new = run(SYMBOL,dst,src,n)
                assert new[:2]==ref[:2],(threshold,n,dst,src)
                assert new[0]==data[:dst]+data[src:src+n]+data[dst+n:]
                assert new[2]==ref[2]
                total += 1
    assert total==960
    print(total,"ARM64 buffer and register comparisons matched. Concurrent ordering requires device tests.")
