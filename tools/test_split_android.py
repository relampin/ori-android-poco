"""Run two real threads with mock DX on Windows, or build the ARM64 test."""
import argparse
from pathlib import Path
import subprocess
from boot import SRC, CC, OUT
from poco_native_jobs import execute

EXPECTED = "split transfers=720 commands=58320 TLS=ok ordering=ok lifetime=ok cancellation=ok shutdown=ok"


def source(host):
    workers=(SRC/"workers.h").read_text(encoding="utf8").split("static int schedule(CPU *c)",1)[0]
    workers=workers.replace('#include "audio_out.h"',"").replace("#pragma once","")
    if host:
        a=workers.index('__attribute__((naked,noinline))')
        b=workers.index('#ifdef ORI_LOGIC_TRIAL',a)
        workers=workers[:a]+"""
static void swap_worker(uint64_t *old,uint64_t *next){
    assert(old[0]==(uintptr_t)GetCurrentFiber());
    SwitchToFiber((void *)(uintptr_t)next[0]);
}
"""+workers[b:]
    return Path(__file__).with_name("split_fixture.c").read_text(encoding="utf8").replace("@workers@",workers)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument("--device",action="store_true")
    modes.add_argument("--host",type=Path,help="Zig executable on Windows")
    parser.add_argument("--first-draw",action="store_true",help="Release at the first draw, even on a short page")
    parser.add_argument("--ready",action="store_true",help="Recheck main eligibility at the draw")
    args=parser.parse_args()
    if args.ready:args.first_draw=True
    folder=OUT/"boot"
    folder.mkdir(exist_ok=True,parents=True)
    host=args.host is not None
    suffix="-ready" if args.ready else "-first" if args.first_draw else ""
    src=folder/(("split_windows" if host else "split_android")+suffix+".c")
    src.write_text(source(host),encoding="utf8")
    binary=folder/("split_windows"+suffix+".exe" if host else "test-split"+suffix)
    flags=["-I",SRC,"-I",OUT/"dx-android/gen","-I",Path(__file__).resolve().parent,"-Werror=format","-fno-strict-aliasing","-fno-stack-protector"]
    if args.first_draw:flags.append("-DORI_SPLIT_FIRST_DRAW")
    if args.ready:flags.append("-DORI_SPLIT_READY")
    if host:
        subprocess.run([args.host,"cc","-O2","-DSPLIT_HOST_TEST",*flags,src,"-o",binary],check=True)
        text=subprocess.check_output([binary],timeout=45,text=True)
    else:
        subprocess.run([*CC,*flags,src,"-llog","-o",binary],check=True)
        if not args.device:
            print("ARM64 executable built",binary)
            return
        text,_,_=execute(binary)
    if EXPECTED not in text:raise ValueError(text[-500:])
    report=folder/(("split244-windows" if host else "split244-android")+suffix+".log")
    report.write_text(text,encoding="utf8")
    print(EXPECTED)


if __name__=="__main__":
    main()
