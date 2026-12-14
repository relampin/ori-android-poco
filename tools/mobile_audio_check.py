"""Exercise the translated audio guard with a synthetic initialized IL2CPP class."""
import struct
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_MEM_FETCH_UNMAPPED, UC_HOOK_CODE, UC_HOOK_MEM_READ
from unicorn.arm64_const import UC_ARM64_REG_SP, UC_ARM64_REG_PC, UC_ARM64_REG_LR, UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2


def check_reset_guard(image, section, entry, copy_plt):
    emu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    ctx, stop = 0x200000000, 0x200008000
    emu.mem_map(ctx, 0x20000)
    code, offset, size = section[3:6]

    def page(cpu, access, addr, width, value, data):
        if not code <= addr < code + size:
            return False
        base = addr & ~4095
        start = offset + base - code
        cpu.mem_map(base, 4096)
        cpu.mem_write(base, image[start:start+4096])
        return True

    emu.hook_add(UC_HOOK_MEM_FETCH_UNMAPPED, page)

    def copy(cpu, addr, length, data):
        dst, src, count = (cpu.reg_read(reg) for reg in (UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2))
        assert count < 4096
        if count:
            cpu.mem_write(dst, bytes(cpu.mem_read(src, count)))
        cpu.reg_write(UC_ARM64_REG_PC, cpu.reg_read(UC_ARM64_REG_LR))

    emu.mem_map(copy_plt & ~4095, 4096)
    emu.hook_add(UC_HOOK_CODE, copy, begin=copy_plt, end=copy_plt)
    for address in (0x1667b3000, 0x166740000, 0x166776000):
        emu.mem_map(address, 4096)

    def word(addr, value):
        emu.mem_write(addr, struct.pack("<Q", value))

    # Simulate initialized IL2CPP class records and metadata-ready flags.
    for address in (0x1667b3045, 0x1667b3019, 0x1667b3035, 0x1667b30b1, 0x1667b3072, 0x1667b3028):
        emu.mem_write(address, b"\x01")
    word(0x166740020, ctx + 0x1000)
    word(0x166776290, ctx + 0x2000)
    word(ctx + 0x1000 + 0xb8, ctx + 0x3000)

    # Match the original null check. The Syncs instance exists but its
    # field at +0x20 is null. Stop before raising the exception.
    word(ctx + 0x2000 + 0xb8, ctx + 0x4000)
    word(ctx + 0x4000 + 0x28, ctx + 0x5000)
    word(ctx + 0x4000 + 0x50, ctx + 0x6000)
    throw_null = entry(0x162290bc0)

    sync_reads = []

    def track_read(cpu, kind, addr, width, value, data):
        sync_reads.append((addr, width))

    field = ctx + 0x5000 + 0x20
    emu.hook_add(UC_HOOK_MEM_READ, track_read, begin=field, end=field + 7)

    def run(guest, arg=0, until=stop):
        emu.mem_write(ctx, bytes(544))
        word(ctx + 8, arg)
        word(ctx + 32, ctx + 0x15000)
        word(ctx + 472, ctx + 0x11000)
        word(ctx + 480, ctx + 0x16000)
        emu.reg_write(UC_ARM64_REG_SP, ctx + 0x1fff0)
        emu.reg_write(UC_ARM64_REG_LR, stop)
        emu.reg_write(UC_ARM64_REG_X0, ctx)
        emu.emu_start(entry(guest), until, count=20000)
        assert emu.reg_read(UC_ARM64_REG_PC) == until, hex(emu.reg_read(UC_ARM64_REG_PC))
        return emu.mem_read(ctx, 1)[0]

    run(0x1647102e0, 0)
    assert run(0x16470ea60) == 0
    run(0x16470cf60, until=throw_null)
    sp, = struct.unpack("<Q", emu.mem_read(ctx + 32, 8))
    pc, = struct.unpack("<Q", emu.mem_read(sp, 8))
    assert pc == 0x16470d055, hex(pc)
    assert sync_reads == [(field, 8)], sync_reads
    print("ARM64 ResetTracking with audio enabled reached the observed null guard at", hex(pc))
    sync_reads.clear()
    run(0x1647102e0, 1)
    assert run(0x16470ea60) == 1
    run(0x16470cf60)
    assert not sync_reads, sync_reads
    print("ARM64 ResetTracking with audio disabled returned without reading the null field")
