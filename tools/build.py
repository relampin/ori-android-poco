"""Cross-compile a small, verifiable arm64-v8a target from the local Steam build."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local"
OUT = ROOT / "build"
FW = LOCAL / "Recomp-Framework-wotw"
BIN = LOCAL / "android-ndk-r27d/toolchains/llvm/prebuilt/windows-x86_64/bin"
CC = [BIN / "clang.exe", "--target=aarch64-linux-android28", "-O2", "-fPIC",
      "-ffunction-sections", "-fdata-sections", "-Wno-parentheses-equality",
      "-I", FW / "runtime"]
# Hash, load address and one deterministic leaf per image. Fixed to Steam 5845748.
MODULES = {
    "main": ("oriwotw.exe", "7f6bf137f31c6e0fb644103a87a0cc66b9354cfd29c97d0ea2751407ff601d22", 0x140000000, 0x1400033f8),
    "unityplayer": ("UnityPlayer.dll", "2b3fb84a9af767dd126ec484e61c1178f3ab5ba8952474c49467d5b0be7b2c0c", 0x160000000, 0x160fcf860),
    "gameassembly": ("GameAssembly.dll", "475827a37396bdfbc6678b8c430f02bcfb6fcae47162d570266911647a341a89", 0x162000000, 0x16382b150),
}


def compile_module(name):
    folder = OUT / name
    # The translator emits full tables even with --only. Exclude them for samples.
    sources = sorted(folder.glob("code_*.c"))
    if name == "main":
        sources.append(folder / "tables.c")
    objects = []
    for src in sources:
        obj = src.with_suffix(".o")
        subprocess.run([*CC, "-c", src, "-o", obj], check=True)
        objects.append(obj)
    if not objects:
        raise RuntimeError(f"No translation found for {name}")
    return objects


def build(game):
    def translate(name):
        file, digest, base, _ = MODULES[name]
        if hashlib.sha256((game / file).read_bytes()).hexdigest() != digest:
            raise RuntimeError(f"{file} does not match the tested Steam build 5845748")
        args = [sys.executable, "-X", "utf8", ROOT / "tools/translate.py", game / file, OUT / name]
        if name != "main":
            args += ["--module", name, "--rebase", f"{base:x}", "--sample", "300"]
        result = subprocess.run(args, check=True, stdout=subprocess.PIPE, encoding="utf8")
        (OUT / name / "translation.log").write_text(result.stdout, encoding="utf8")
        print(name, result.stdout, flush=True)
        return compile_module(name)

    OUT.mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        objects = [obj for group in pool.map(translate, MODULES) for obj in group]
    # Keep only the three isolated functions. No unresolved calls or fake OS services.
    subprocess.run([*CC, "-Wl,-z,max-page-size=16384", "-Wl,--gc-sections", "-Wl,--no-undefined", ROOT / "tools/probe.c",
                    *objects, "-o", OUT / "arm64-probe"], check=True)
    subprocess.run([sys.executable, ROOT / "tools/check.py", game], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("game", type=Path)
    build(parser.parse_args().game.resolve())
