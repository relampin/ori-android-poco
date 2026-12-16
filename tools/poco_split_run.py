"""Start a single 0.20.44 experiment and save private, PID-filtered evidence."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from datetime import datetime
import json
from pathlib import Path
import re
import subprocess
from threading import Event
import time

from phone_test import device
from poco_frames import ADB, PACKAGE, collect
from poco_reuse import start
from poco_split import analyze

TAGS=("OriNative","OriJobs","OriPerf","OriTextures")
MODES=("splitcost","splitorder","split")


def stream(lines,pid,handles,ready):
    pattern=re.compile(rf"^\S+ \S+\s+{pid}\s+(\d+)\s+I (Ori\w+)\s*:\s*(.*)$")
    tid=None
    collecting=False
    for line in lines:
        m=pattern.match(line)
        if not m or m[2] not in handles:continue
        tag,msg=m[2],m[3]
        handles[tag].write(line)
        handles[tag].flush()
        if tag=="OriNative":
            if msg=="GuestSurface request=1280x720":
                tid=int(m[1])
            if not collecting and tid and re.match(r"Live \d+ \d+ \d+ 299 ",msg):
                ready(tid)
                collecting=True
        if tag=="OriJobs" and msg.startswith("Split"):
            print(msg,flush=True)
            if msg.startswith("SplitCancel"):raise RuntimeError("O executor cancelou o ensaio.")
            if msg.startswith("SplitEnd "):return
    raise RuntimeError("Coleta interrompida antes do último quadro.")


def measure(mode):
    phone,info=device()
    serial=phone("get-serialno")
    pid=start(mode,connected=(phone,info))
    folder=Path(__file__).resolve().parents[1]/"build/managed/device-runs"
    folder.mkdir(parents=True,exist_ok=True)
    prefix=f"foreground-244-{pid}-"+datetime.now().strftime("%Y%m%d-%H%M%S-")
    def path(suffix):return folder/(prefix+suffix)
    print(path(""),flush=True)
    print("Abra o save Normal a 0% no Pântano Tinteiro e deixe o personagem parado.",flush=True)
    stop=Event()
    sf=None
    with ExitStack() as stack:
        files={k:stack.enter_context(path(k+".log").open("x",encoding="utf8")) for k in TAGS}
        pool=stack.enter_context(ThreadPoolExecutor(max_workers=2))
        def ready(tid):
            nonlocal sf
            sf=pool.submit(collect,serial,pid,tid,path("sf.jsonl"),1200,stop=stop)
        proc=subprocess.Popen([ADB,"-s",serial,"logcat",f"--pid={pid}","-v","threadtime",
                               "-s",*[k+":I" for k in TAGS]],
                              stdout=subprocess.PIPE,encoding="utf8",errors="replace")
        try:
            reader=pool.submit(stream,proc.stdout,pid,files,ready)
            deadline=time.monotonic()+1200
            while not reader.done():
                if time.monotonic()>deadline:raise TimeoutError("Tempo de coleta esgotado.")
                if sf and sf.done():
                    sf.result()
                    raise RuntimeError("O SurfaceFlinger encerrou antes do ensaio.")
                if not sf and phone("shell",f"pidof {PACKAGE} || true")!=str(pid):
                    raise RuntimeError("O processo do teste mudou.")
                time.sleep(5)
            reader.result()
            # Allow the last Live timestamp to arrive in SurfaceFlinger.
            time.sleep(5)
        finally:
            stop.set()
            if proc.poll() is None:proc.terminate()
            proc.wait(timeout=8)
    if not sf:raise RuntimeError("Faltou a superfície do jogo.")
    sf.result()
    events=[json.loads(s) for s in path("sf.jsonl").read_text(encoding="utf8").splitlines()]
    def text(tag):return path(tag+".log").read_text(encoding="utf8")
    r=analyze(text("OriJobs"),text("OriTextures"),text("OriPerf"),text("OriNative"),pid,events)
    if (r["diagnostic"],r["order_only"])!=(mode=="splitcost",mode=="splitorder"):
        raise RuntimeError("O modo executado diverge do solicitado.")
    path("conditions.json").write_text(json.dumps(r,indent=2),encoding="utf8")
    print(path("conditions.json"))
    if r["diagnostic"]:
        print("Limite inferior da CPU simultânea em ms por quadro",r["concurrent_cpu_lower_ms_frame"])
    else:
        print("FPS de referência",r["reference_fps"],"FPS do teste",r["display"]["trial"]["fps"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=MODES)
    measure(parser.parse_args().mode)
