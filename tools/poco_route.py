"""Measure jump, right, jump and left on an already verified 720p save."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import time
from threading import Event
from phone_test import device
from poco_frames import PACKAGE,collect,parse
from poco_workers import rows

# Centers from GamePad.onSizeChanged on the tested 2712 by 1220 panel.
JUMP=(2456,1027,180)
CYCLE=(JUMP,(442,920,260),JUMP,(149,920,260))


def guard(status,pid):
    lines=status.splitlines()
    if (not lines or lines[0]!=str(pid) or "showing=false" not in status or
        not re.search(r"mCurrentFocus=.*com\.poiopro\.orinative/com\.poiopro\.orinative\.MainActivity}",status)
        or "mHoldScreenWindow=" not in status or
        not re.search(r"mHoldScreenWindow=.*com\.poiopro\.orinative/",status)):
        raise ValueError("Expected the unlocked game in foreground")
    temp=re.search(r"temperature: (\d+)",status)
    heat=re.search(r"Thermal Status: (\d+)",status)
    if not temp or int(temp[1])>=445 or not heat or int(heat[1])>=2:
        raise ValueError("Temperature is high or unknown")


def state(log,pid,tid,unit,first,initial_keys,count,*,resumed=False):
    # Read-only checks before every action. Stop on user input, another
    # scene, inactive variant, a black sample or a change of presenter.
    played=[]
    latest=None
    for worker,msg in rows(log,pid,"OriJobs"):
        if msg.startswith("LogicCancel "):raise ValueError("Variant cancelled")
        m=re.fullmatch(r"Play(Start|Active) frame=(\d+) unit=(\d+)",msg)
        if m:
            if resumed:
                if unit not in (2471,2510,2540,2541) or worker!=tid or int(m[3])!=unit or m[1]!="Active":
                    raise ValueError("Unexpected resumed session")
                if int(m[2])<first:continue
            elif not played and m[1]!="Start":
                raise ValueError("Play start not observed")
            if (worker!=tid or int(m[3])!=unit or
                (played and (m[1]!="Active" or int(m[2])!=played[-1]+120))):
                raise ValueError("Incomplete play log")
            played.append(int(m[2]))
    for _,msg in rows(log,pid,"OriNative"):
        m=re.fullmatch(r"Live (\d+) \d+ \d+ (-?\d+) \d+ (\d+) \d+",msg)
        if m and int(m[1])>=first:
            if int(m[2])!=299:raise ValueError("Scene changed")
            latest=int(m[1]),int(m[3])
        if (m:=re.fullmatch(r"Surface 0 nonblack=0 frame=(\d+)",msg)) and int(m[1])>=first:
            raise ValueError("Black frame")
    if not latest or not initial_keys+max(0,count-1)<=latest[1]<=initial_keys+count:
        raise ValueError("Unexpected input count or missing sample")
    if not played or played[0]!=first or latest[0]>played[-1]+120:
        raise ValueError("Missing play confirmation")
    return latest,played


def idle_keys(display):
    """Menu inputs can vary. Require one stable counter throughout the idle test."""
    baseline=display.get("all",{}).get("keys")
    if type(baseline) is not int or baseline<0:raise ValueError("Invalid input baseline")
    for name in ("first","trial","last","all"):
        part=display.get(name,{})
        if part.get("scene")!=299 or part.get("keys")!=baseline:
            raise ValueError("Scene or input changed during the idle comparison")
    return baseline


def play_keys(log,pid,tid,unit,first,*,resumed=False):
    samples=[]
    for _,msg in rows(log,pid,"OriNative"):
        m=re.fullmatch(r"Live (\d+) \d+ \d+ (-?\d+) (\d+) (\d+) (\d+)",msg)
        if m and int(m[1])>=first:samples.append(tuple(map(int,m.groups())))
    tail=samples[-3:]
    if (len(tail)<3 or any(s[1]!=299 or not s[4] for s in tail)
            or len({s[2:4] for s in tail})!=1 or not tail[0][0]<tail[1][0]<tail[2][0]):
        raise ValueError("Wait for three stable live samples after PlayStart")
    keys=tail[-1][3]
    _,played=state(log,pid,tid,unit,first,keys,0,resumed=resumed)
    if len(played)<2:raise ValueError("Wait for PlayActive")
    return keys


def next_record(prefix):
    stem=prefix+"movement"
    index=1
    while True:
        name=stem if index==1 else f"{stem}-{index}"
        files=Path(name+".jsonl"),Path(name+".json")
        if not any(p.exists() for p in (*files,files[0].with_suffix(".log"))):return files
        index+=1


def steady_start(log,pid,unit=2471):
    """Require the exact requested play path, including the 0.20.54 trials."""
    if unit not in (2471,2540,2541):raise ValueError("Unknown steady session")
    jobs=list(rows(log,pid,"OriJobs"))
    starts=[(t,m) for t,m in jobs if m.startswith("PlayStart ")]
    if len(starts)!=1 or any(m.startswith(("Logic","MainWindow")) for _,m in jobs):
        raise ValueError("Expected a single steady play session")
    tid,line=starts[0]
    start=re.fullmatch(rf"PlayStart frame=(\d+) unit={unit}",line)
    if not start or tid<=0 or not int(start[1]) or int(start[1])%120:
        raise ValueError("Unexpected steady play mode")
    first=int(start[1])
    native=list(rows(log,pid,"OriNative"))
    surfaces=[(t,m) for t,m in native if m.startswith("GuestSurface request=")]
    if surfaces!=[(tid,"GuestSurface request=1280x720")]:
        raise ValueError("Unexpected steady render surface")
    if [(t,m) for t,m in native if m.startswith("CopyTrial supported=")]!=[(tid,"CopyTrial supported=1 run=2")]:
        raise ValueError("Missing RCpc playback")
    if any(rows(log,pid,"OriPerf")) or any(
            m.startswith(("PresentProbe ","ActorMesh ")) or "inspect=1" in m
            for _,m in rows(log,pid,"OriTextures")):
        raise ValueError("Profiling active")
    play_keys(log,pid,tid,unit,first)
    return tid,first


def resumed_steady_start(saved,log,pid,unit=2471):
    """Validate the original start separately from a new, continuous measurement."""
    tid,origin=steady_start(saved,pid,unit)
    frames=[]
    for t,line in rows(log,pid,"OriJobs"):
        if line.startswith(("Logic","MainWindow","PlayStart")):
            raise ValueError("Unexpected benchmark or session restart")
        m=re.fullmatch(rf"PlayActive frame=(\d+) unit={unit}",line)
        if m:
            if t!=tid:raise ValueError("Presenter changed")
            frames.append(int(m[1]))
    if len(frames)<4 or frames[-4]<=origin or (frames[-4]-origin)%120:
        raise ValueError("Missing steady play confirmations")
    if any(rows(log,pid,"OriPerf")) or any(m.startswith(("GuestSurface ","CopyTrial exit"))
                                           for _,m in rows(log,pid,"OriNative")):
        raise ValueError("Unexpected restart or profiling")
    if any(m.startswith(("PresentProbe ","ActorMesh ")) or "inspect=1" in m
           for _,m in rows(log,pid,"OriTextures")):
        raise ValueError("Profiling active")
    first=frames[-4]
    play_keys(log,pid,tid,unit,first,resumed=True)
    return tid,first


def steady_measure(prefix,pid,launch_log=None):
    if pid<=0:raise ValueError("Invalid PID")
    phone,info=device()
    if (info["model"]!="2311DRK48I" or phone("shell",f"pidof {PACKAGE} || true")!=str(pid)
            or phone("shell",f"dumpsys package {PACKAGE} | grep versionName | head -1").strip() not in ("versionName=0.20.47","versionName=0.20.48","versionName=0.20.49","versionName=0.20.50","versionName=0.20.51")):
        raise ValueError("Expected the current POCO 0.20.47/48/49/50/51 process")
    log=phone("shell",f"logcat -d --pid={pid} -v threadtime -s OriNative:I OriJobs:I OriPerf:I OriTextures:I")
    if launch_log is None:
        tid,first=steady_start(log,pid)
    else:
        tid,first=resumed_steady_start(Path(launch_log).read_text(encoding="utf8"),log,pid)
    return run_route(prefix,phone,info,pid,tid,2471,first,None,log,resumed=launch_log is not None)


def native_resume(log,pid,tid,first):
    """Start a fresh route after log rotation, never reconstruct missing samples."""
    confirmations=[]
    for worker,msg in rows(log,pid,"OriJobs"):
        m=re.fullmatch(r"PlayActive frame=(\d+) unit=2510",msg)
        if worker!=tid or not m or int(m[1])<=first or (int(m[1])-first)%120:
            raise ValueError("Unexpected native trial, cancellation or restart")
        confirmations.append(int(m[1]))
    if len(confirmations)<4 or any(b-a!=120 for a,b in zip(confirmations,confirmations[1:])):
        raise ValueError("Missing native confirmations")
    if any(rows(log,pid,"OriPerf")) or any(m.startswith(("GuestSurface ","CopyTrial exit"))
                                            for _,m in rows(log,pid,"OriNative")):
        raise ValueError("Unexpected restart or profiling")
    anchor=confirmations[-4]
    play_keys(log,pid,tid,2510,anchor,resumed=True)
    return anchor


def measure(prefix,play_pid=None):
    def path(suffix):return Path(prefix+suffix)
    if play_pid is None:
        report=json.loads(path("conditions.json").read_text(encoding="utf8"))
        keys=idle_keys(report["display"])
    else:
        # This path checks configuration only. Never restore a rejected idle result.
        from poco_logic import analyze
        def read(tag):return path(tag+".log").read_text(encoding="utf8")
        report=analyze(read("OriJobs"),read("OriTextures"),read("OriPerf"),play_pid)
        surface=[(t,m) for t,m in rows(read("OriNative"),play_pid,"OriNative") if m.startswith("GuestSurface request=")]
        if surface!=[(report["host_tid"],"GuestSurface request=1280x720")]:
            raise ValueError("Unexpected render surface")
    pid,tid,unit=report["pid"],report["host_tid"],report["unit"]
    if report["diagnostic"] or unit not in (2462,2463,2470,2480,2490,2510) or not all(isinstance(v,int) and v>0 for v in (pid,tid)):
        raise ValueError("Expected a clean combined run")
    if report["frames"]!=1440:raise ValueError("Unexpected initial state")
    first=report["start"]+1560
    phone,info=device()
    if unit==2510 and play_pid is not None:
        log=phone("shell",f"logcat -d --pid={pid} -v threadtime -s OriNative:I OriJobs:I OriPerf:I")
        if "PlayStart " not in log:
            from poco_split_run import check_context
            saved=json.loads(path("conditions.json").read_text(encoding="utf8"))
            if (not saved.get("direct_context") or any(saved[k]!=report[k] for k in
                    ("pid","host_tid","start","owner","unit","windows","diagnostic")) or
                    phone("shell",f"dumpsys package {PACKAGE} | grep versionName | head -1")!="versionName=0.20.51"):
                raise ValueError("Expected a validated clean native 426 session")
            check_context(read("OriNative"),pid,tid,False,saved["stream_hints"])
            anchor=native_resume(log,pid,tid,first)
            return run_route(prefix,phone,info,pid,tid,unit,anchor,None,log,resumed=True)
    return run_route(prefix,phone,info,pid,tid,unit,first,None if play_pid is not None else keys)


def run_route(prefix,phone,info,pid,tid,unit,first,keys,launch=None,*,resumed=False,resources=None,
              capture_history=None):
    standalone=keys is None
    if info["model"]!="2311DRK48I" or phone("shell","wm size")!="Physical size: 1220x2712":
        raise ValueError("Unexpected screen")
    serial=phone("get-serialno")
    def status():
        guard(phone("shell",f"""pidof {PACKAGE}
dumpsys window policy | grep showing= | head -1
dumpsys battery | grep 'temperature:'
dumpsys thermalservice | grep 'Thermal Status:' | head -1
dumpsys window | grep -E 'mCurrentFocus|mHoldScreenWindow'"""),pid)
    def history():
        if capture_history is not None:
            return capture_history()
        return phone("shell",f"logcat -d --pid={pid} -v threadtime -s OriNative:I OriJobs:I | "
                   "grep -E 'PlayStart |PlayActive |LogicCancel |Live |Surface 0 nonblack=0 '")
    if standalone:keys=play_keys(history(),pid,tid,unit,first,resumed=resumed)
    if resources and keys != resources.get("expected_keys",keys):
        raise ValueError("Input count changed while preparing the route")
    def check(n):
        log=history()
        event=state(log,pid,tid,unit,first,keys,n,resumed=resumed)
        status()
        return event
    check(0)
    stop=Event()
    data,summary=next_record(prefix)
    if launch is not None:
        with data.with_suffix(".log").open("x",encoding="utf8") as f:f.write(launch)
    with ThreadPoolExecutor(max_workers=1) as pool:
        running=pool.submit(collect,serial,pid,tid,data,105,stop=stop)
        try:
            time.sleep(5)
            (start,_),_=check(0)
            t0=time.monotonic()
            if not data.exists() or not data.stat().st_size:raise ValueError("Missing display data")
            steps=CYCLE*4
            if resources and resources["route"]=="hill":
                right=(442,920,1150)
                steps=(right,right,JUMP,right,right,JUMP,right,right)*2
            climb=resources and resources["route"]=="climb"
            commands=(["keycombination -t 1250 KEYCODE_DPAD_RIGHT KEYCODE_SPACE"]*8 if climb else
                      [f"swipe {x} {y} {x} {y} {ms}" for x,y,ms in steps])
            for index,command in enumerate(commands):
                i=index*2 if climb else index
                time.sleep(max(0,t0+3.9*i-time.monotonic()))
                if running.done():
                    running.result()
                    raise ValueError("Stopped collecting")
                check(i)
                # Restrict the tap to this exact foreground process.
                focus=PACKAGE+"/"+PACKAGE+".MainActivity"
                ack=phone("shell",f'if [ "$(pidof {PACKAGE})" = "{pid}" ] && '
                    f'dumpsys window | grep mCurrentFocus | grep -qF "{focus}" && '
                    f'dumpsys window policy | grep showing= | head -1 | grep -q false; '
                    f'then input {command} && echo OK; fi')
                if ack!="OK":raise ValueError("Touch refused")
            time.sleep(6)
            (last,end_keys),activation=check(16)
            if end_keys!=keys+16:raise ValueError("Incomplete route")
            deadline=time.monotonic()+18
            while activation[-1]<last:
                if time.monotonic()>=deadline:raise ValueError("Final window not confirmed")
                time.sleep(1)
                _,activation=check(16)
            time.sleep(5)
        finally:stop.set()
        running.result()
    events=list(map(json.loads,data.read_text().splitlines()))
    measured=[]
    result=parse(events,pid,start,last,allow_input=True,intervals_ns=measured)
    if result["keys"]!=keys or result["input_delta"]!=16 or result["tid"]!=tid or result["scene"]!=299:
        raise ValueError("Route mismatch")
    from poco_trace_windows import display_pairs,display_gaps
    pairs=display_pairs(events,start,last,measured)
    gaps=display_gaps(events,pairs)
    for gap in gaps:
        gap["elapsed_ms"]=round((gap["end_ns"]-pairs[0][0])/1e6,3)
    result.update(unit=unit,activation=activation,above_200_ms=len(gaps),
                  display_gaps=gaps,standalone=standalone,resumed=resumed)
    if resources is not None:
        result["resources"]=resources
    with summary.open("x",encoding="utf8") as f:json.dump(result,f,indent=2)
    print(summary)
    print(json.dumps(result))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix",help="Evidence prefix for a combined experiment or launcher session")
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument("--play-pid",type=int,help="Validate the active play phase independently of idle FPS")
    modes.add_argument("--steady-pid",type=int,help="Measure an existing 0.20.47/48/49/50/51 launcher session (426 and 610)")
    parser.add_argument("--launch-log",type=Path,help="Original verified launcher log for the same PID after logcat rotation")
    args=parser.parse_args()
    if args.launch_log and args.steady_pid is None:parser.error("--launch-log requires --steady-pid")
    if args.steady_pid is not None:steady_measure(args.prefix,args.steady_pid,args.launch_log)
    else:measure(args.prefix,args.play_pid)
