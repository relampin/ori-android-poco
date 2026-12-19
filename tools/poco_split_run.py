"""Start a single renderer or memory preparation experiment and save private, PID-filtered evidence."""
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
from poco_reuse import start,LOGIC_RELEASES,VERSIONS
from poco_split import analyze

TAGS=("OriNative","OriJobs","OriPerf","OriTextures")
PREP=tuple(k for k,v in LOGIC_RELEASES.items() if v>=45)
MODES=("splitcost","splitorder","split",*PREP)


class IncompleteLog(RuntimeError):
    pass


def retry_empty_log(files,attempt,current,pid):
    # Never splice separate readings once any of the four tags was seen.
    return attempt==0 and current==str(pid) and not any(f.tell() for f in files.values())


def stream(lines,pid,handles,ready,*,prep=False):
    pattern=re.compile(rf"^\S+ \S+\s+{pid}\s+(\d+)\s+I (Ori\w+)\s*:\s*(.*)$")
    tid=None
    collecting=False
    metered=False
    end_frame=worker_frame=None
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
        if tag=="OriJobs" and prep and msg.startswith(("Logic","Prep","Pair","Block","Scan","Combined","Main","Wide","Render","Lane")):
            print(msg,flush=True)
            if msg.startswith("LogicCancel"):raise RuntimeError("Preparação cancelada.")
            if msg.startswith("LogicStart "):metered=" details=1 " in msg
            if msg.startswith("LogicEnd "):
                end_frame=int(re.match(r"LogicEnd frame=(\d+) ",msg)[1])
                if not metered or worker_frame==end_frame:return
        # The runtime can log LogicEnd before it flushes the last worker
        # costs. Stop on the matching WorkerEnd, not on the next frame.
        if prep and tag=="OriPerf" and msg.startswith("WorkerEnd "):
            worker_frame=int(re.match(r"WorkerEnd frame=(\d+) ",msg)[1])
            if end_frame is not None:
                if worker_frame!=end_frame:raise RuntimeError("Janela de CPU final ausente.")
                return
        if tag=="OriJobs" and not prep and msg.startswith("Split"):
            print(msg,flush=True)
            if msg.startswith("SplitCancel"):raise RuntimeError("O executor cancelou o ensaio.")
            if msg.startswith("SplitEnd "):return
    raise IncompleteLog("Coleta interrompida antes do último quadro.")


def preparation_report(text,pid,events,details,unit=610):
    from poco_logic import analyze as logic,analyze_display,by_frequency
    from poco_dual import with_display
    from poco_workers import rows
    r=logic(text("OriJobs"),text("OriTextures"),text("OriPerf"),pid)
    if r["unit"]!=unit or r["diagnostic"]!=details:raise ValueError("Wrong preparation mode")
    native=text("OriNative")
    surface=[]
    colors=[]
    for tid,line in rows(native,pid,"OriNative"):
        if line.startswith("GuestSurface request="):surface.append((tid,line))
        m=re.fullmatch(r"Surface 0 nonblack=(\d+) frame=(\d+)",line)
        if m and r["start"]<int(m[2])<=r["start"]+1440:
            if not int(m[1]):raise ValueError("Black frame during preparation")
            colors.append(int(m[2]))
    if surface!=[(r["host_tid"],"GuestSurface request=1280x720")]:
        raise ValueError("Unexpected render resolution")
    points=[r["start"]]+colors+[r["start"]+1441]
    if any(not 0<b-a<=125 for a,b in zip(points,points[1:])):raise ValueError("Missing color samples")
    if details:
        display=with_display(r,native,events)["display"]
        # Keep thermal and scheduling context without exporting metered FPS.
        keys=("rss_kib","battery_deci_c","thermal_status","cpu_khz","first","last","seconds")
        r["conditions"]={arm:{k:sample[k] for k in keys if k in sample}
                         for arm,sample in display.items()}
    else:r=analyze_display(r,native,events)
    r["frequency_check"]=by_frequency(r,events)
    return r


def resumed_pid(phone,info,pid,mode):
    """Collect an Android restart without injecting input or restarting it."""
    if (mode not in PREP or info["model"]!="2311DRK48I" or pid<=0 or
        phone("shell",f"pidof {PACKAGE} || true")!=str(pid) or
        VERSIONS.get(phone("shell",f"dumpsys package {PACKAGE} | grep versionName | head -1")
                     .strip().removeprefix("versionName="),0)<LOGIC_RELEASES[mode]):
        raise SystemExit("Processo ou versão incompatível com a retomada.")
    # The log analyzer checks the original resolution, trial unit, worker
    # timer and complete schedule. Never infer the experiment from the PID.
    print("POCO X6 Pro",mode,"720p PID",pid)
    return pid


def check_context(native,pid,tid,details,hints):
    from poco_workers import rows
    tag=f"GuestLocal direct=1 stream={int(hints)} ready={int(hints)} timing={int(details)}"
    records=[(owner,line) for owner,line in rows(native,pid,"OriNative") if line.startswith("GuestLocal ")]
    if records!=[(tid,tag)]:raise ValueError("Wrong execution context or streaming mode")


def measure(mode,attach_pid=None,stream_hints=False):
    phone,info=device()
    serial=phone("get-serialno")
    pid=(start(mode,connected=(phone,info),stream_hints=stream_hints) if attach_pid is None else
         resumed_pid(phone,info,attach_pid,mode))
    folder=Path(__file__).resolve().parents[1]/"build/managed/device-runs"
    folder.mkdir(parents=True,exist_ok=True)
    prep=mode.startswith("logic")
    version=phone("shell",f"dumpsys package {PACKAGE} | grep versionName | head -1").strip()
    release=200+VERSIONS[version.removeprefix("versionName=")]
    prefix=f"foreground-{release}-{pid}-"+datetime.now().strftime("%Y%m%d-%H%M%S-")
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
        for attempt in range(2):
            proc=subprocess.Popen([ADB,"-s",serial,"logcat",f"--pid={pid}","-v","threadtime",
                                   "-s",*[k+":I" for k in TAGS]],
                                  stdout=subprocess.PIPE,encoding="utf8",errors="replace")
            try:
                reader=pool.submit(stream,proc.stdout,pid,files,ready,prep=prep)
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
                break
            except IncompleteLog:
                current=phone("shell",f"pidof {PACKAGE} || true")
                if not retry_empty_log(files,attempt,current,pid):raise
                print("Logcat vazio. Reconectando ao mesmo processo.",flush=True)
            finally:
                if sf:stop.set()
                if proc.poll() is None:proc.terminate()
                proc.wait(timeout=8)
    if not sf:raise RuntimeError("Faltou a superfície do jogo.")
    sf.result()
    events=[json.loads(s) for s in path("sf.jsonl").read_text(encoding="utf8").splitlines()]
    def text(tag):return path(tag+".log").read_text(encoding="utf8")
    if prep:
        unit={"logicpair":1426,"logicblock":1330,"logic610":610,"logicscan":323,
              "logicduo":2462,"logictrio":2463,"logicmain":2470,"logicwide":2480,
              "logicrender":2490,"logiclanes":2491,"logicnative":2510}[mode.removesuffix("cost").removesuffix("play")]
        r=preparation_report(text,pid,events,mode.endswith("cost"),unit)
    else:
        r=analyze(text("OriJobs"),text("OriTextures"),text("OriPerf"),text("OriNative"),pid,events)
        if (r["diagnostic"],r["order_only"])!=(mode=="splitcost",mode=="splitorder"):
            raise RuntimeError("O modo executado diverge do solicitado.")
    if release>=250 and prep:
        check_context(text("OriNative"),pid,r["host_tid"],r["diagnostic"],stream_hints)
        r.update(direct_context=True,stream_hints=stream_hints)
    elif stream_hints:raise ValueError("Wrong release")
    path("conditions.json").write_text(json.dumps(r,indent=2),encoding="utf8")
    print(path("conditions.json"))
    if prep and r["diagnostic"] and r["unit"] in (1426,1330,323,2470,2480,2510):
        print("CPU da tarefa 0 poupada por quadro em ms",r["savings_ms_frame"]["logic_cpu_ms_frame"])
    elif prep and r["diagnostic"]:
        print("CPU da tarefa 11 poupada por quadro em ms",r["savings_ms_frame"]["render_cpu_ms_frame"])
        if r["unit"]==2491:
            print("Sobreposição mínima em ms por quadro",*(r[arm]["overlap_lower_ms_frame"] for arm in ("reference","trial")))
    elif r["diagnostic"]:
        print("Limite inferior da CPU simultânea em ms por quadro",r["concurrent_cpu_lower_ms_frame"])
    else:
        print("FPS de referência",r["reference_fps"],"FPS do teste",r["display"]["trial"]["fps"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=MODES)
    parser.add_argument("--attach-pid",type=int,help="Coletar uma retomada da 0.20.45 a 0.20.51 sem reiniciar o aplicativo.")
    parser.add_argument("--stream-hints",action="store_true")
    args=parser.parse_args()
    measure(args.mode,args.attach_pid,args.stream_hints)
