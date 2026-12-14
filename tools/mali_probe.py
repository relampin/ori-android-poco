"""Sonda independente do Poco X6 Pro com Arm libGPUCounters.

Execute com .local/venv/Scripts/python.exe -B tools/mali_probe.py e a opção desejada.
Sem opções, compila para ARM64 com o NDK r27d. A revisão oficial da biblioteca está
em REVISION e deve ficar em .local/libGPUCounters.

  --run                  Compila, envia apenas a sonda, torna-a executável e coleta.
  --collect --samples 16 Usa a sonda já instalada por 4 s, sem reinstalar nem compilar.

O CSV e o log ficam em build/mali. O intervalo pretendido é de 250 ms. epoch_ms
é o relógio do celular ao fim da coleta. interval_ns é a duração reportada pelo
driver. Os contadores medem toda a GPU, incluindo outros processos.

active_cycles conta ciclos com trabalho pendente, inclusive esperas por memória.
Na G615 a Arm usa MaliGPUAnyQueueActiveCy para evitar o erro do GPU_ACTIVE bruto.
frag_queue_cycles, vert_queue_cycles e compute_queue_cycles contam ciclos com
tarefas emitidas por fila, descontando espera por atribuição. As filas se sobrepõem.
external_read_bytes e external_write_bytes são transferências no barramento externo
da GPU. Para bytes/s, divida os bytes pela duração real em segundos.

gpu_clock_cycles são os ciclos totais que o driver informou no mesmo intervalo.
Se faltar ou for zero, não há denominador para a fração de ciclos ativos. Com
amostras válidas, divida a soma de active_cycles pela soma de gpu_clock_cycles
das mesmas linhas. Isso mede ciclos com fila ocupada, sem atribuição por aplicativo.
Um resultado todo zerado requer nova medição durante uma cena em movimento.

Referência da Arm em https://arm-software.github.io/libGPUCounters/
"""
import argparse
from datetime import datetime
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ARM = ROOT / ".local/libGPUCounters"
REVISION = "438edc2d42aa1d96e81c4a91875aa7d109544a0e"
OUT = ROOT / "build/mali"
PROBE = OUT / "ori_mali_probe"
CLANG = ROOT / ".local/android-ndk-r27d/toolchains/llvm/prebuilt/windows-x86_64/bin/clang++.exe"
ADB_EXE = ROOT / ".local/platform-tools/adb.exe"
REMOTE = "/data/local/tmp/ori_mali_probe"


def build():
    if not ARM.is_dir():
        raise SystemExit("Clone https://github.com/ARM-software/libGPUCounters.git into .local/libGPUCounters "
                         "and check out " + REVISION)
    if subprocess.check_output(["git", "-C", ARM, "rev-parse", "HEAD"], text=True).strip() != REVISION:
        raise SystemExit("Unexpected libGPUCounters revision. Expected " + REVISION)
    OUT.mkdir(parents=True, exist_ok=True)
    # The pinned hwcpipe and device targets contain only these two source trees.
    libs = [ARM / "backend/device", ARM / "hwcpipe"]
    flags = ["--target=aarch64-linux-android28", "-std=c++17", "-O2", "-fno-exceptions", "-fno-rtti",
             "-DNDEBUG", "-DHWCPIPE_DEVICE_BUILDING=1", "-static-libstdc++", "-Werror=format",
             "-Wl,-z,max-page-size=16384", "-Wl,--strip-all"]
    for lib in libs:
        for name in ("include", "src"):
            flags.extend(["-I", lib / name])
    sources = [p for lib in libs for p in sorted((lib / "src").rglob("*.cpp"))]
    env = dict(os.environ, TEMP=str(OUT), TMP=str(OUT), TMPDIR=str(OUT))
    subprocess.run([CLANG, *flags, *sources, ROOT / "tools/mali_probe.cpp", "-o", PROBE],
                   env=env, cwd=OUT, check=True)
    print(PROBE, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--run", action="store_true", help="Compilar, instalar a sonda e coletar")
    mode.add_argument("--collect", action="store_true", help="Coletar com a sonda já instalada")
    parser.add_argument("--samples", type=int, default=8, metavar="N", help="1 a 40 amostras (padrão 8)")
    args = parser.parse_args()
    if not 1 <= args.samples <= 40:
        parser.error("Expected 1 to 40 samples")
    if not args.collect:
        build()
    if args.run or args.collect:
        devices = subprocess.check_output([ADB_EXE, "devices"], text=True)
        found = [line.split()[0] for line in devices.splitlines() if line.endswith("\tdevice")]
        if len(found) != 1:
            raise SystemExit("Conecte somente o POCO autorizado.")
        ADB = [ADB_EXE, "-s", found[0]]
        if subprocess.check_output([*ADB, "shell", "getprop", "ro.product.device"], text=True).strip() != "duchamp":
            raise SystemExit("Aparelho inesperado.")
    if args.run:
        subprocess.run([*ADB, "push", PROBE, REMOTE], check=True, timeout=30)
        # ADB on Windows sends this executable as a regular non-executable file.
        subprocess.run([*ADB, "shell", "chmod", "700", REMOTE], check=True, timeout=10)
    if not (args.run or args.collect):
        return
    OUT.mkdir(parents=True, exist_ok=True)
    result = subprocess.run([*ADB, "shell", "-T", REMOTE, str(args.samples)], timeout=25, capture_output=True)
    stem = OUT / datetime.now().strftime("mali-%Y%m%d-%H%M%S-%f")
    stem.with_suffix(".log").write_bytes(result.stderr)
    print(stem.with_suffix(".log"), file=sys.stderr, flush=True)
    sys.stderr.buffer.write(result.stderr)
    if result.stdout:
        stem.with_suffix(".csv").write_bytes(result.stdout)
        sys.stdout.buffer.write(result.stdout)
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
