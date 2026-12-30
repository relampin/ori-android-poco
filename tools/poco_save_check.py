"""Build the isolated save test for Android. Pass --device to run on the POCO."""
import argparse
import json
import subprocess
from boot import CC, FLAGS, OUT, ROOT, SRC
from poco_native_jobs import execute


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", action="store_true")
    args = parser.parse_args()
    where = OUT / "managed"
    where.mkdir(parents=True, exist_ok=True)
    obj = where / "poco-save.o"
    exe = where / "poco-save"
    subprocess.run([*FLAGS, "-DPOCO_SCENE", "-DAK_OFFLINE", "-DLOAD_UNITY",
                    "-I", OUT / "dx-android/gen", "-I", OUT / "coverage/unity",
                    "-c", SRC / "boot.c", "-o", obj], check=True)
    subprocess.run([*CC, "-DPROFILE_TEST", "-Wl,--gc-sections,--wrap=write,--wrap=fsync",
                    obj, SRC / "managed/profile_store.c", ROOT / "tools/test_poco_save.c",
                    "-o", exe], check=True)
    if not args.device:
        return
    output, report, tag = execute(exe)
    report["output"] = output.splitlines()
    path = where / "device-runs" / ("save-056-" + tag + ".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding="utf8")
    print(path, output, sep="\n")
    expected = [f"{mode} {op} stages=2 status=0" for mode in ("write", "fsync")
                for op in ("delete", "move", "copy", "attributes", "mkdir", "rmdir", "close")]
    if report["output"] != expected + ["failures=0"]:
        raise ValueError("Failed device profile checks")


if __name__ == "__main__":
    main()
