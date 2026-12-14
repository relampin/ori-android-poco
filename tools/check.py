"""Compare original x64 and linked ARM64 leaf functions in isolated CPU tests."""
from pathlib import Path
import json
import random
import struct
import sys

import lief
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_LR, UC_ARM64_REG_SP, UC_ARM64_REG_PC
from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RSP, UC_X86_REG_RIP
from build import MODULES, OUT

CODE, STATE, STACK, CTX, STOP = 0x100000, 0x102000, 0x104000, 0x106000, 0x108000


def machine(arch, mode, code):
    uc = Uc(arch, mode)
    uc.mem_map(CODE, 0x10000)
    uc.mem_write(CODE, code)
    return uc


def compare(game, elf, name):
    file, _, base, addr = MODULES[name]
    pe = lief.parse(str(game / file))
    raw = bytes(pe.get_content_from_virtual_address(addr - base, 128))
    sym = elf.get_symbol(f"F_{addr:x}")
    if not sym or not sym.size:
        raise ValueError(f"Missing ARM64 code for {name}")
    native = bytes(elf.get_content_from_virtual_address(sym.value, sym.size))
    x86 = machine(UC_ARCH_X86, UC_MODE_64, raw)
    arm = machine(UC_ARCH_ARM64, UC_MODE_ARM, native)
    rng = random.Random(5845748)
    cases = [0, 1, 3, 4, 7, 0xe06d7363, 0x80000000, 0xffffffff, 0xffffffffffffffff,
             0x0000000100000002] + [rng.getrandbits(64) for _ in range(90)]
    for case in cases:
        rcx = CTX if name == "unityplayer" else case
        for cpu in (x86, arm):
            cpu.mem_write(STACK, struct.pack("<Q", STOP) + bytes(56))
            cpu.mem_write(CTX + 32, struct.pack("<Q", case))
        for reg, value in zip((UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RSP),
                              (0, rcx, case, STACK)):
            x86.reg_write(reg, value)
        x86.emu_start(CODE, STOP, count=256)
        # The translated procedure takes CPU* in x0. First five fields of cpu.h:
        # rax, rcx, rdx, rbx, rsp.
        arm.mem_write(STATE, struct.pack("<5Q", 0, rcx, case, 0, STACK) + bytes(984))
        arm.reg_write(UC_ARM64_REG_X0, STATE)
        arm.reg_write(UC_ARM64_REG_SP, STACK - 256)
        arm.reg_write(UC_ARM64_REG_LR, STOP)
        arm.emu_start(CODE, STOP, count=256)
        if x86.reg_read(UC_X86_REG_RIP) != STOP or arm.reg_read(UC_ARM64_REG_PC) != STOP:
            raise RuntimeError(f"Did not return: {name}, {case}")
        got = struct.unpack("<5Q", arm.mem_read(STATE, 40))
        if (got[0], got[4]) != (x86.reg_read(UC_X86_REG_RAX), x86.reg_read(UC_X86_REG_RSP)) or (
                arm.mem_read(STACK, 64) != x86.mem_read(STACK, 64)):
            raise RuntimeError(f"Divergence: {name}, {case}")
    return len(cases)


if __name__ == "__main__":
    elf = lief.parse(str(OUT / "arm64-probe"))
    if elf.header.machine_type != lief.ELF.ARCH.AARCH64 or elf.interpreter != "/system/bin/linker64":
        raise ValueError("Expected Android AArch64 dynamic executable")
    counts = {name: compare(Path(sys.argv[1]), elf, name) for name in MODULES}
    report = {"steam_build": 5845748, "target": "aarch64-linux-android28",
              "test": "Unicorn x64 vs ARM64, one isolated function per module",
              "matched": counts, "physical_device_tested": False, "game_started": False}
    print(json.dumps(report, indent=2))
    (OUT / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
