"""Run the real lower-bound lookup on ARM64 with synthetic GFunc tables."""
from pathlib import Path
from tempfile import TemporaryDirectory
from bisect import bisect_left
import struct,subprocess
import lief
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM,UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_LR,UC_ARM64_REG_SP,UC_ARM64_REG_X0,UC_ARM64_REG_X1,UC_ARM64_REG_X2

root=Path(__file__).resolve().parents[1]
clang=root/".local/android-ndk-r27d/toolchains/llvm/prebuilt/windows-x86_64/bin/clang.exe"
with TemporaryDirectory() as tmp:
    elf_path=Path(tmp)/"dispatch"
    subprocess.run([clang,"--target=aarch64-linux-android28","-O2","-ffreestanding","-static","-nostdlib",
        "-Wl,-e,lookup","-Wl,--image-base=0x4000000","-I",root/"android","-x","c","-","-o",elf_path],
        input=r"""
#include <stdint.h>
typedef struct { uint64_t addr; void *fn; } GFunc;
#include "dispatch_cache.h"
int lookup(const GFunc *table,int count,uint64_t target){
    return dispatch_index(table,count,target);
}
""",text=True,check=True)
    elf=lief.parse(str(elf_path))
    cpu=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
    cpu.mem_map(0x4000000,0x800000)
    for seg in elf.segments:
        if seg.type==lief.ELF.Segment.TYPE.LOAD:cpu.mem_write(seg.virtual_address,bytes(seg.content))
    base,stop=0x1000000,0x13f0000
    cpu.mem_map(base,0x400000)
    counter=[0]
    def count(*_):counter[0]+=1
    cpu.hook_add(UC_HOOK_CODE,count)
    def lookup(seq,key):
        counter[0]=0
        for r,x in ((UC_ARM64_REG_X0,base),(UC_ARM64_REG_X1,len(seq)),(UC_ARM64_REG_X2,key),
                    (UC_ARM64_REG_LR,stop),(UC_ARM64_REG_SP,stop-32)):cpu.reg_write(r,x)
        cpu.emu_start(elf.get_symbol("lookup").value,stop,count=1200)
        assert cpu.reg_read(UC_ARM64_REG_X0)==bisect_left(seq,key)
        return counter[0]
    def table(seq):
        cpu.mem_write(base,b"".join(struct.pack("<QQ",v,0) for v in seq))
    start=0x162000000
    full=list(range(start,start+65536*16,16))
    table(full)
    cold=lookup(full,full[12345])
    hot=lookup(full,full[12345])
    assert hot<cold
    for i in range(0,len(full),257):
        for x in (full[i],full[i]+1):lookup(full,x)
    for value in (0,start-1,2**64-1,full[-1],full[12345]):lookup(full,value)
    # Change tables, forcing a duplicate at the old cached index.
    other=full[:12344]+[full[12345]]*2
    table(other)
    lookup(other,full[12345])
    lookup(other[:3],full[12345])
    lookup([],full[12345])
    print("ARM64: lookup matches lower_bound for misses, duplicates and table changes.",
          "Cold/hot instructions",cold,hot)
