"""Offline dependency test for a measured 16-byte Unity loop, never linked into the APK.

Execute the original ARM64 loop on private scratch data. Changing the order of
three chunks is a counterexample search, not a concurrency or performance test.
"""
from hashlib import sha256
from itertools import permutations
from pathlib import Path
from random import Random
import struct

import lief
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import (UC_ARM64_REG_PC, UC_ARM64_REG_X0, UC_ARM64_REG_X1,
                                UC_ARM64_REG_X2, UC_ARM64_REG_X11, UC_ARM64_REG_X13,
                                UC_ARM64_REG_X16, UC_ARM64_REG_X17)

OBJ=Path(__file__).resolve().parents[1]/"build/managed/unity-mobile/chunk_0330.o"
CODE,BUF=0x4000000,0x5000000


def main():
    section=lief.parse(str(OBJ))
    raw=bytes(section.get_section(".text.F_1608c3ca0").content[0x1324:0x1370])
    if sha256(raw).hexdigest()!="85559528dd378ed503f6099dea96313c3b58cbc31d1c6bbe03f7f8a0b46fe38c":
        raise ValueError("Recheck loop boundaries, branches and register mapping")
    cpu=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
    cpu.mem_map(CODE,4096)
    cpu.mem_map(BUF,4096)
    cpu.mem_write(CODE,raw)
    data=Random(330).randbytes(4096)

    def run(src,dst,spans):
        cpu.mem_write(BUF,data)
        tail=None
        for first,last in spans:
            a,b=BUF+src+16*first,BUF+dst+16*first
            for reg,val in [(UC_ARM64_REG_X16,a),(UC_ARM64_REG_X17,b),
                            (UC_ARM64_REG_X0,a&7),(UC_ARM64_REG_X1,b&7),
                            (UC_ARM64_REG_X2,last-first)]:
                cpu.reg_write(reg,val)
            cpu.emu_start(CODE,CODE+len(raw),count=32*(last-first))
            assert cpu.reg_read(UC_ARM64_REG_PC)==CODE+len(raw)
            assert cpu.reg_read(UC_ARM64_REG_X2)==0
            assert cpu.reg_read(UC_ARM64_REG_X16)==BUF+src+16*last
            assert cpu.reg_read(UC_ARM64_REG_X17)==BUF+dst+16*last
            # Preserve the last logical block, independent of completion order.
            if last==n:
                tail=struct.pack("<QQ",cpu.reg_read(UC_ARM64_REG_X11),cpu.reg_read(UC_ARM64_REG_X13))
        return bytes(cpu.mem_read(BUF,len(data))),tail

    compared=overlap=changed=0
    for n in [3,4,5,7,8,16,31,63]:
        cuts=(0,n//3,2*n//3,n)
        spans=list(zip(cuts,cuts[1:]))
        for src in range(1200,1208):
            for dst in [*range(8),*range(2440,2448),src+16*n,src-16*n]:
                ref=run(src,dst,[(0,n)])
                expected=bytearray(data)
                expected[dst:dst+16*n]=data[src:src+16*n]
                assert ref==(bytes(expected),data[src+16*n-16:src+16*n])
                for order in permutations(spans):
                    assert run(src,dst,order)==ref,(src,dst,n,order)
                    compared+=1
            # Negative control. A later chunk can read bytes written earlier.
            for delta in (1,4,8,15,16,17,31):
                dst=src+delta
                ref=run(src,dst,[(0,n)])
                overlap+=1
                changed+=run(src,dst,reversed(spans))[0]!=ref[0]
    assert changed>0
    print(f"ARM64 private disjoint ranges: {compared} matched. "
          f"Overlapping forward copies: {changed}/{overlap} changed when reversed.")


if __name__=="__main__":main()
