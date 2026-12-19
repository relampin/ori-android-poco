"""Isolate the block fill seen in the 0.20.53 climbing trace. No APK changes."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
import subprocess
from tempfile import TemporaryDirectory

from boot import FLAGS, OUT
from poco_native_jobs import execute


def source():
    # Reference stays in the user's local build. Both paths receive the
    # same artificial callback, so this cannot validate the guest ABI.
    text = (OUT/"coverage/unity/chunk_0282.c").read_text(encoding="utf8")
    body = text.split("void F_160749060(CPU *c) {", 1)[1].split("\n}", 1)[0]
    if hashlib.sha256(body.encode()).hexdigest() != "c499164bb1cae597b22f332b7de39fe551b520da42b1f4647d8a13f5f529ea9c":
        raise ValueError("Different Unity reference")
    if body.count("call_ind(c, t);") != 1:
        raise ValueError("Unexpected palette callback")
    body = body.replace("call_ind(c, t);", "palette(c);")
    return (Path(__file__).with_suffix(".c").read_text(encoding="utf8") +
            "\n__attribute__((noinline)) void reference(CPU *c) {" + body + "\n}\n")


def compile_test(binary, flags):
    subprocess.run([*FLAGS, "-O2", "-fhosted", "-fno-strict-aliasing", "-fwrapv", "-ffp-contract=off",
                    *flags, "-x", "c", "-", "-o", binary], input=source(), text=True, check=True)


def smoke():
    import lief
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
    from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_SP, UC_ARM64_REG_PC, UC_ARM64_REG_X0
    with TemporaryDirectory() as tmp:
        out = Path(tmp)/"smoke"
        compile_test(out, ["-DCHECK_ONLY", "-static", "-nostdlib", "-Wl,-e,smoke",
                           "-Wl,--image-base=0x4000000"])
        elf = lief.parse(str(out))
        u = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        u.mem_map(0x4000000, 0x3000000)
        for seg in elf.segments:
            if seg.type == lief.ELF.Segment.TYPE.LOAD:
                u.mem_write(seg.virtual_address, bytes(seg.content))
        u.reg_write(UC_ARM64_REG_LR, 0x6ffff00)
        u.reg_write(UC_ARM64_REG_SP, 0x6fff000)
        u.emu_start(elf.entrypoint, 0x6ffff00, count=4000000)
        if u.reg_read(UC_ARM64_REG_PC) != 0x6ffff00 or u.reg_read(UC_ARM64_REG_X0):
            raise ValueError(("Smoke test failed", hex(u.reg_read(UC_ARM64_REG_X0))))
        print("16 ARM64 fill comparisons passed")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--device", action="store_true")
    args = p.parse_args()
    smoke()
    exe = OUT/"boot/test-bc3-fill"
    exe.parent.mkdir(exist_ok=True, parents=True)
    compile_test(exe, [])
    if not args.device:
        return
    output, report, tag = execute(exe)
    header, *lines = output.splitlines()
    if header != "smoke=16 endpoints=65536 pixels=equal" or len(lines) != 12:
        raise ValueError(output)
    runs = [list(map(int, row.split())) for row in lines]
    if [r[0] for r in runs] != [0, 1, 1, 0]*3 or any(min(t, cpu) <= 0 for _, t, cpu in runs):
        raise ValueError(output)
    for i, variant in enumerate(("reference", "fill")):
        rows = [r for r in runs if r[0] == i]
        report[variant] = dict(wall_ms=median(r[1] for r in rows)/1e6,
                               cpu_ms=median(r[2] for r in rows)/1e6)
    path = OUT/"managed/device-runs"/("bc3-fill-253-" + tag + ".json")
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(dict(report, output=output), indent=2), encoding="utf8")
    print(path, report, output, sep="\n")


if __name__ == "__main__":
    main()
