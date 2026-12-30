"""Merge local 0.20.56 ARM64 training profiles with the project's NDK."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile
from build import BIN, OUT


def merge(inputs):
    inputs = [p.resolve(strict=True) for p in inputs]
    tool = BIN / "llvm-profdata.exe"
    output = OUT / "managed/ori-056.profdata"
    if not inputs or len(set(inputs)) != len(inputs):
        raise ValueError("Duplicate input")
    for path in inputs:
        if path.suffix != ".profraw" or not path.stat().st_size:
            raise ValueError(f"Missing raw counters in {path}")
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        merged = Path(tmp) / output.name
        subprocess.run([tool, "merge", "-o", merged, *inputs], check=True)
        report = subprocess.check_output(
            [tool, "show", "--all-functions", "--counts", merged], text=True)
        if "Instrumentation level: IR" not in report or not re.search(
                r"^  ori_wide_[^\n]+:\s+Hash:[^\n]+\s+Counters: \d+\s+Block counts: \[[^\]]*[1-9]",
                report, re.MULTILINE):
            raise ValueError("Empty or incompatible training run. Check the wide profile.")
        merged.replace(output)
    print(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path, nargs="+")
    merge(parser.parse_args().inputs)
