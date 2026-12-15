"""Check the second candidate offline. Never link this test into an APK."""
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import hashlib
import re
import struct
import subprocess

import lief
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import (UC_ARM64_REG_LR, UC_ARM64_REG_SP, UC_ARM64_REG_PC,
                                UC_ARM64_REG_X0, UC_CPU_ARM64_MAX)
from boot import BIN, FLAGS, SRC
from mobile_unity import source, mobile, digest, opts
from mobile_rcpc import instructions

SYMBOL = "F_160b0b6b0"
CALLER = "F_160b0fb50"
REFERENCE = "ori_standard_gather"
TRIAL = "ori_rcpc_gather"


def callsites(path):
    data = subprocess.check_output([BIN/"llvm-objdump.exe", "-r", path], text=True)
    section = ""
    result = []
    for line in data.splitlines():
        if line.startswith("RELOCATION RECORDS FOR"):
            section = line
        match = re.fullmatch(r"([a-f0-9]+)\s+R_AARCH64_CALL26\s+(\S+)",line)
        if match and match[2] in (SYMBOL,REFERENCE,TRIAL):
            assert section == f"RELOCATION RECORDS FOR [.text.{CALLER}]:" and match[2] == SYMBOL
            result.append(int(match[1],16))
    return result


def build(folder):
    src = source/"chunk_0426.c"
    obj = mobile/"chunk_0426.o"
    assert digest(src) == "f94251af49b6eefb9548dc489c8a9bb34fcd39faafafa36674f2dde213cdba36"
    assert digest(obj) == "bc851ab48a6b2424ac2984076a93ce780ef09582eae836714a50e3f61ac56c45"
    text = src.read_text(encoding="utf8")
    definition = f"void {SYMBOL}(CPU *c) {{"
    assert text.count(definition) == 1
    start = text.index(definition)
    fragment = text[start:text.index("\n}",start)]
    assert hashlib.sha256(fragment.encode()).hexdigest() == "7fa6ffaee1718afe3d82d6dddbf100f16284da07ecb1069c6bceb785be4742fd"
    fragment += "\n}\n"
    # Changing the symbol in the entire object would silently redirect the
    # four calls to the reference. Rename only the definition in a test copy.
    ref, trial = folder/"ref.o", folder/"trial.o"
    cc = [*FLAGS,"-O1",*opts[1:],"-I",SRC,"-I",source,"-x","c","-","-c"]
    subprocess.run([*cc,"-o",ref],input=text.replace(definition,definition.replace(SYMBOL,REFERENCE)),
                   text=True,check=True)
    subprocess.run([*cc,"-march=armv8-a+rcpc","-o",trial],
                   input='#include "imports.h"\n'+fragment.replace(SYMBOL,TRIAL),
                   text=True,check=True)
    assert callsites(obj) == callsites(ref) == [0xecc,0xf94,0x1a0c,0x1af0]
    assert instructions(obj,CALLER) == instructions(ref,CALLER)
    old = instructions(obj,SYMBOL)
    new = instructions(trial,TRIAL)
    assert old == instructions(ref,REFERENCE) == [line.replace("ldapr","ldar") for line in new]
    assert [sum(op in line for line in new) for op in ("ldapr","stlr","dmb")] == [6,7,13]
    elf = folder/"gather"
    subprocess.run([BIN/"ld.lld.exe","-static","--gc-sections","--entry="+REFERENCE,
                    "--undefined="+TRIAL,"--image-base=0x4000000",ref,trial,"-o",elf],check=True)
    print("4 internal calls target the selector, caller unchanged,",len(old),"instructions, 6 acquire substitutions")
    return elf


def compare(path):
    elf = lief.parse(str(path))
    cpu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    cpu.ctl_set_cpu_model(UC_CPU_ARM64_MAX)
    cpu.mem_map(0x4000000,0x200000)
    for seg in elf.segments:
        if seg.type == lief.ELF.Segment.TYPE.LOAD:
            cpu.mem_write(seg.virtual_address,bytes(seg.content))
    state, buf, stack, stop = 0x1000000,0x1010000,0x1020000,0x1030000
    cpu.mem_map(state,0x40000)
    rng = Random(426)
    data = rng.randbytes(4096)
    registers = rng.randbytes(4096)
    saved = rng.randbytes(4096)

    def run(symbol, dst, src, index, n):
        cpu.mem_write(buf,data)
        cpu.mem_write(buf,struct.pack("<Q",buf+dst))
        cpu.mem_write(state,registers)
        cpu.mem_write(stack,saved)
        for idx,value in ((1,buf),(2,index),(4,stack+2048),(8,n),(9,buf+src)):
            cpu.mem_write(state+8*idx,struct.pack("<Q",value & ((1<<64)-1)))
        for reg,value in ((UC_ARM64_REG_X0,state),(UC_ARM64_REG_LR,stop),(UC_ARM64_REG_SP,stop+4096)):
            cpu.reg_write(reg,value)
        cpu.emu_start(elf.get_symbol(symbol).value,stop,count=20000)
        assert cpu.reg_read(UC_ARM64_REG_PC) == stop
        return [cpu.mem_read(addr,4096) for addr in (buf,state,stack)]

    count = 0
    for n in (-2,0,1,2,3,4,5,7,8,9,16,31):
        for index in (-3,0,1,3):
            for offset in range(4):
                src = 1024 + offset
                first = src + 4*index
                for dst in (2048+offset,first,first-1,first+1,first+16):
                    ref = run(REFERENCE,dst,src,index,n)
                    assert ref == run(TRIAL,dst,src,index,n)
                    expected = bytearray(data)
                    cursor = dst
                    for i in range(n):
                        pos = first + 16*i
                        expected[cursor:cursor+4] = expected[pos:pos+4]
                        cursor += 4
                    struct.pack_into("<Q",expected,0,buf+cursor)
                    assert ref[0] == expected,(n,index,src,dst)
                    count += 1
    print(count,"ARM64 comparisons of cursor, data, registers and guest stack passed")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        compare(build(Path(tmp)))
