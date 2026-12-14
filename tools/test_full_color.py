"""Compile and exercise the Android pixel counter on padded ARM64 fixtures."""
from pathlib import Path
from tempfile import TemporaryDirectory
import struct,subprocess
import lief
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_LR,UC_ARM64_REG_SP,UC_ARM64_REG_X0,UC_ARM64_REG_X1,UC_ARM64_REG_X2
root=Path(__file__).resolve().parents[1]
src=root/"android/dx"
assert (src/"full_color.h").exists(),"No full-image probe"
clang=root/".local/android-ndk-r27d/toolchains/llvm/prebuilt/windows-x86_64/bin/clang++.exe"
with TemporaryDirectory() as tmp:
    out=Path(tmp)/"count"
    subprocess.run([clang,"--target=aarch64-linux-android28","-std=c++17","-O2","-fPIC","-ffreestanding","-fno-stack-protector",
                    "-static","-nostdlib","-Wl,-e,count","-Wl,--image-base=0x4000000","-I",src,"-x","c++","-","-o",out],
        input=r'''
#include <stdint.h>
#include "full_color.h"
extern "C" void count(const uint8_t* base, unsigned format, PixelCount* out){
    *out=fullColor(base,20,4,2,format,1,0,2,2);
}''',text=True,check=True)
    elf=lief.parse(str(out))
    cpu=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
    cpu.mem_map(0x4000000,0x800000)
    for seg in elf.segments:
        if seg.type==lief.ELF.Segment.TYPE.LOAD:cpu.mem_write(seg.virtual_address,bytes(seg.content))
    base,stop,result=0x1000000,0x10f0000,0x1010000
    cpu.mem_map(base,0x100000)
    def count(fmt,values):
        cpu.mem_write(base,struct.pack("<10I",*values))
        for r,v in [(UC_ARM64_REG_X0,base),(UC_ARM64_REG_X1,fmt),(UC_ARM64_REG_X2,result),
                    (UC_ARM64_REG_LR,stop),(UC_ARM64_REG_SP,stop-32)]:cpu.reg_write(r,v)
        cpu.emu_start(elf.get_symbol("count").value,stop,count=50000)
        return struct.unpack("<6I",cpu.mem_read(result,24))
    assert count(28,[1,0xff000000,2,0,99,0,0,0,0,99])==(8,2,4,1,1,0)
    assert count(26,[0,1,31<<6,0,42,0,7<<17,31<<27,0,42])==(8,2,4,2,1,2)
    assert count(26,[0]*10)==(8,0,4,0,0,0)
    assert count(39,[1]*10)==(0,0,0,0,0,0)
    print("All rows counted, viewport clipped, alpha and row padding ignored, non-finite R11G11B10 flagged.")
