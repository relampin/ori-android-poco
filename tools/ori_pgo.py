"""Merge local ARM64 training profiles with the project's NDK."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
from build import BIN, OUT


PARTIALS = (60, 360, 720)


def check_write(text, pid, frames=1200):
    """Do not accept a stale raw file from a recycled Android PID."""
    from poco_workers import rows
    if pid <= 0 or frames not in (*PARTIALS, 1200):
        raise ValueError("Invalid PID or snapshot")
    prefix = "PGO write=" if frames == 1200 else f"PGO snapshot={frames} rc="
    writes = [(tid, msg) for tid, msg in rows(text, pid, "OriNative") if msg.startswith(prefix)]
    if len(writes) != 1 or writes[0][1] != f"{prefix}0 pid={pid}":
        raise ValueError("Missing or failed PGO write for this process")
    ready = False
    for tid, msg in rows(text, pid, "OriJobs"):
        if msg.startswith("LogicCancel "):
            raise ValueError("Cancelled training session")
        event = "PlayStart" if frames == 60 else "PlayActive"
        if tid == writes[0][0] and re.fullmatch(event + r" frame=\d+ unit=254[01]", msg):
            ready = True
    if not ready:
        raise ValueError("No active training batch on the writing thread")


def pull(pid, frames=1200):
    from phone_test import device
    from poco_reuse import PACKAGE
    phone, info = device()
    if info["model"] != "2311DRK48I" or pid <= 0:
        raise ValueError("Unexpected POCO or PID")
    version = phone("shell", f"dumpsys package {PACKAGE} | grep versionName | head -1")
    if version.strip() not in ("versionName=0.20.56-pgo-train","versionName=0.20.57-pgo-train"):
        raise ValueError("Install the signed training APK before collecting")
    log = phone("shell", f"logcat -d --pid={pid} -v threadtime -s OriNative:I OriJobs:I")
    check_write(log, pid, frames)
    suffix = "" if frames == 1200 else f".partial-{frames}"
    output = OUT / f"managed/ori-056-{pid}{suffix}.profraw"
    remote = f"/sdcard/Android/data/{PACKAGE}/files/{output.name}"
    digest = phone("shell", "sha256sum", remote).split()[0]
    if not output.exists():
        with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
            downloaded = Path(tmp) / output.name
            phone("pull", remote, downloaded)
            if hashlib.sha256(downloaded.read_bytes()).hexdigest() != digest:
                raise ValueError("Incomplete transfer")
            downloaded.rename(output)
    if hashlib.sha256(output.read_bytes()).hexdigest() != digest:
        raise ValueError("A different profile with this PID is already on the PC")
    return output


def coverage(report, table):
    """Match LLVM IR records to the training build. Block counts are not timings."""
    if "Instrumentation level: IR" not in report:
        raise ValueError("Expected IR instrumentation")
    hits = {}
    pattern = (r"^  ori_wide_(F_[0-9a-f]+):\s+Hash:[^\n]+\s+Counters: (\d+)"
               r"\s+Block counts: \[([0-9, \n]+)\]")
    for match in re.finditer(pattern, report, re.MULTILINE):
        name, count, raw = match.groups()
        values = [int(value) for value in raw.split(",")]
        if name in hits or len(values) != int(count):
            raise ValueError("Duplicate or incomplete LLVM counters for "+name)
        hits[name] = any(values)
    if hits.keys() != table.keys() or not any(hits.values()):
        raise ValueError(f"Empty or incompatible profile ({len(hits)} of {len(table)} functions)")
    result = {}
    for module in sorted({row[0] for row in table.values()}):
        flags = [hits[name] for name, row in table.items() if row[0] == module]
        result[module] = dict(executed=sum(flags), compiled=len(flags))
    return result


def merge(inputs):
    inputs = [p.resolve(strict=True) for p in inputs]
    tool = BIN / "llvm-profdata.exe"
    output = OUT / "managed/ori-056.profdata"
    if not inputs or len(set(inputs)) != len(inputs):
        raise ValueError("Duplicate input")
    if any(".partial-" in p.name for p in inputs):
        # LLVM writes cumulative counters. Combining snapshots would duplicate
        # the beginning of the session and bias the production binary.
        if len(inputs) != 1 or not re.fullmatch(r"ori-056-\d+\.partial-(60|360|720)\.profraw", inputs[0].name):
            raise ValueError("Inspect one partial snapshot at a time")
        output = output.parent / inputs[0].with_suffix(".profdata").name
    for path in inputs:
        if path.suffix != ".profraw" or not path.stat().st_size:
            raise ValueError(f"Missing raw counters in {path}")
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        merged = Path(tmp) / output.name
        subprocess.run([tool, "merge", "-o", merged, *inputs], check=True)
        report = subprocess.check_output(
            [tool, "show", "--all-functions", "--counts", merged], text=True)
        audit = json.loads((output.parent/"unity-mobile/task0-pgo-train/audit.json").read_text())
        if audit["selected"] != 594 or len(audit["table"]) != 594:
            raise ValueError("Unexpected training inventory")
        stats = coverage(report, audit["table"])
        receipt = dict(coverage=stats, fingerprint=audit["fingerprint"],
                       raw_sha256=[hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs],
                       profile_sha256=hashlib.sha256(merged.read_bytes()).hexdigest())
        if len(set(receipt["raw_sha256"])) != len(inputs):
            raise ValueError("Repeated raw profile content")
        merged.replace(output)
        output.with_suffix(".profile.json").write_text(json.dumps(receipt, indent=2), encoding="utf8")
    print(output, stats)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path, nargs="*")
    parser.add_argument("--poco", type=int, metavar="PID", help="Check logcat and pull this process's profile")
    parser.add_argument("--snapshot", type=int, choices=PARTIALS, help="Read a diagnostic snapshot separately")
    args = parser.parse_args()
    if (args.poco is not None) == bool(args.inputs):
        parser.error("Supply local profiles or --poco PID")
    if args.snapshot and args.poco is None:
        parser.error("--snapshot requires --poco")
    merge([pull(args.poco, args.snapshot or 1200)] if args.poco is not None else args.inputs)
