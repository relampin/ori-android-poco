"""Exercise the opt-in experiment gate and UV summaries on synthetic ARM64 data."""
from pathlib import Path
from tempfile import TemporaryDirectory
import struct,subprocess
import lief
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_LR,UC_ARM64_REG_SP,UC_ARM64_REG_X0,UC_ARM64_REG_X1,UC_ARM64_REG_X2
root=Path(__file__).resolve().parents[1]
src=root/"android/dx"
assert (src/"blur_probe.h").is_file(),"No opt-in blur experiment"
clang=root/".local/android-ndk-r27d/toolchains/llvm/prebuilt/windows-x86_64/bin/clang++.exe"
with TemporaryDirectory() as tmp:
    out=Path(tmp)/"probe"
    subprocess.run([clang,"--target=aarch64-linux-android28","-std=c++17","-O2","-fPIC","-ffreestanding","-fno-stack-protector",
                    "-static","-nostdlib","-Wl,-e,probe","-Wl,--image-base=0x4000000","-I",src,"-x","c++","-","-o",out],
        input=r'''
#include <stdint.h>
#include "blur_probe.h"
extern "C" unsigned probe(unsigned flags,unsigned frame,const uint8_t *v){
    if(flags==10)return uvFlags(v,0.8f);
    return probeSource(flags&1,frame,flags&2,flags&4);
}''',text=True,check=True)
    elf=lief.parse(str(out))
    cpu=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
    cpu.mem_map(0x4000000,0x800000)
    for seg in elf.segments:
        if seg.type==lief.ELF.Segment.TYPE.LOAD:cpu.mem_write(seg.virtual_address,bytes(seg.content))
    base,stop=0x1000000,0x10f0000
    cpu.mem_map(base,0x100000)
    def run(flags,frame=0,v=0):
        cpu.mem_write(base,struct.pack("<f",v))
        for r,x in [(UC_ARM64_REG_X0,flags),(UC_ARM64_REG_X1,frame),(UC_ARM64_REG_X2,base),
                    (UC_ARM64_REG_LR,stop),(UC_ARM64_REG_SP,stop-32)]:cpu.reg_write(r,x)
        cpu.emu_start(elf.get_symbol("probe").value,stop,count=300)
        return cpu.reg_read(UC_ARM64_REG_X0)&0xffffffff
    for f in (3800,4200,5500,6000):
        for flags in range(8):
            expected=1 if flags==3 and f in (4200,5500) else 2 if flags==5 and f==5500 else 0
            assert run(flags,f)==expected,(flags,f)
    assert [run(10,v=v) for v in (0,-2,0.8,1,2,float("nan"),float("inf"))]==[1,1,15,7,3,0,0]
print("ARM64: control frames intact, opt-in and stage gate verified, UV categories verified.")
