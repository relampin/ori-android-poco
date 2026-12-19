"""Compile and optionally run the resource trial with scratch buffers on the POCO."""
import argparse
import json
import subprocess
from boot import CC, OUT, SRC
from poco_native_jobs import execute


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", action="store_true")
    args = parser.parse_args()
    exe = OUT / "boot/test-resources"
    exe.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([*CC, "-I", SRC, "-fno-strict-aliasing", "-fwrapv", "-ffp-contract=off",
                    "-Werror=format", SRC / "managed/native_jobs.c", SRC.parent / "tools/test_resources.c",
                    "-llog", "-o", exe], check=True)
    if args.device:
        output, report, tag = execute(exe)
        if "guard=ok contention=ok restarts=30 reads=2700 modes=8" not in output or output.count("pixels=equal") != 8:
            raise ValueError(output)
        path = OUT / "managed/device-runs" / ("resources-252-" + tag + ".json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(dict(report, result=output), indent=2), encoding="utf8")
        print(path, output, sep="\n")


if __name__ == "__main__":
    main()
