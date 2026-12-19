"""Bounded area probe after a verified scene-299 run on the POCO.

Never use this variable route to report game FPS. Stop sending commands
on an incoming scene, missing image, unexpected input, lock or heat.
"""
import argparse
import json
from pathlib import Path
import re
import time

from phone_test import device
from poco_route import PACKAGE,guard
from poco_workers import rows
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from poco_frames import collect
from poco_transition import analyze,display_stalls

# Same touch centers as the controlled route. No menu or interaction key.
RIGHT=(442,920,1150)
LEFT=(149,920,1150)
JUMP=(2456,1027,180)


def latest(log,pid):
    entries=[]
    image=None
    for _,msg in rows(log,pid,"OriNative"):
        m=re.fullmatch(r"Live (\d+) \d+ \d+ (-?\d+) (\d+) (\d+) (\d+)",msg)
        if m:entries.append(tuple(map(int,m.groups())))
        color=re.fullmatch(r"Surface 0 nonblack=(\d+) frame=(\d+)",msg)
        if color:image=tuple(map(int,color.groups()))
    if not entries:raise ValueError("No live game")
    f,scene,blocks,keys,_=entries[-1]
    if image is None or f-image[1]>130:raise ValueError("Stale color sample")
    return f,scene,blocks,keys,image[0]


def accept(sample,frame,keys):
    f,scene,blocks,count,color=sample
    if f<frame or count>keys or count<keys-1:raise ValueError("Unexpected input or frame order")
    if scene!=299 or color<=0:return "stop"
    if f==frame or count!=keys:return "wait"
    return "go"


def check_release(run,version):
    if not run.get("direct_context") or run["frames"]!=1440 or (
        run["unit"],version) not in ((2490,"versionName=0.20.50"),(2490,"versionName=0.20.51"),
                                    (2510,"versionName=0.20.51")):
        raise ValueError("Expected a complete 0.20.50/51 trial on the matching APK")


def probe(prefix,direction):
    def path(s):return Path(prefix+s)
    run=json.loads(path("conditions.json").read_text())
    pid=run["pid"]
    phone,info=device()
    if info["model"]!="2311DRK48I" or phone("shell","wm size")!="Physical size: 1220x2712":
        raise ValueError("Unexpected device")
    check_release(run,phone("shell",f"dumpsys package {PACKAGE} | grep versionName | head -1"))
    def check_phone():
        guard(phone("shell",f"""pidof {PACKAGE}
dumpsys window policy | grep showing= | head -1
dumpsys battery | grep 'temperature:'
dumpsys thermalservice | grep 'Thermal Status:' | head -1
dumpsys window | grep -E 'mCurrentFocus|mHoldScreenWindow'"""),pid)
    def history():
        return phone("shell",f"logcat -d --pid={pid} -v threadtime -s OriNative:I OriPerf:I OriJobs:I | "
                     "grep -E 'Live |PlayActive |LogicCancel |FrameIO |StreamHints |SlowFrame |Surface 0 nonblack='")
    check_phone()
    log=history()
    start=latest(log,pid)
    f,scene,blocks,keys,color=start
    if scene!=299 or f<run["start"]+1560 or color<=0 or "LogicCancel " in log:
        raise ValueError("Wrong scene or inactive image")
    if not run["diagnostic"] and not re.search(rf"PlayActive frame=\d+ unit={run['unit']}\b",log):
        raise ValueError("Missing play confirmation")
    tag="area-"+direction+"-"+str(time.time_ns())
    actions=[]
    print(tag,start,flush=True)
    stop=Event()
    raw=path(tag+".jsonl")
    pool=ThreadPoolExecutor(max_workers=1)
    future=pool.submit(collect,phone("get-serialno"),pid,run["host_tid"],raw,200,stop=stop)
    try:
        walk=RIGHT if direction=="right" else LEFT
        for i,(x,y,ms) in enumerate((walk,walk,JUMP,walk,walk,JUMP,walk,walk)):
            deadline=time.monotonic()+18
            while True:
                if future.done():
                    future.result()
                    raise ValueError("Surface collection stopped")
                check_phone()
                log=history()
                now=latest(log,pid)
                verdict=accept(now,f,keys+i)
                if verdict=="stop" or "LogicCancel " in log:
                    print("Stopped before new input",now,flush=True)
                    return
                if verdict=="go":break
                if time.monotonic()>=deadline:raise ValueError("No fresh live sample")
                time.sleep(1)
            f=now[0]
            # Re-check ownership and foreground directly at the input boundary.
            ack=phone("shell",f'if [ "$(pidof {PACKAGE})" = "{pid}" ] && '
                      f'dumpsys window | grep mCurrentFocus | grep -qF "{PACKAGE}/{PACKAGE}.MainActivity" && '
                      f'dumpsys window policy | grep showing= | head -1 | grep -q false; '
                      f'then input swipe {x} {y} {x} {y} {ms} && echo OK; fi')
            if ack!="OK":raise ValueError("Touch refused")
            actions.append(dict(frame=f,keys=now[3],touch=[x,y,ms]))
            time.sleep(2)
    finally:
        time.sleep(5)
        stop.set()
        pool.shutdown()
        log=history()
        end=latest(log,pid)
        if end[3]!=keys+len(actions):print("Unconfirmed input count",flush=True)
        # PID-filtered operational counters only. No screenshots or profile files.
        with path(tag+".log").open("x",encoding="utf8") as out:out.write(log)
        result=dict(start=start,end=end,actions=actions,diagnostic=run["diagnostic"],
                    confirmed=end[3]==keys+len(actions),changed=end[1]!=start[1])
        future.result()
        events=list(map(json.loads,raw.read_text(encoding="utf8").splitlines()))
        if actions and end[0]>start[0]:
            result["display"]=display_stalls(events,pid,start[0],end[0])
        if run["diagnostic"]:
            native="".join(line+"\n" for line in log.splitlines() if "I OriNative" in line and "FrameIO " in line)
            # Recover the validated context line from this exact process.
            header=next(line for line in path("OriNative.log").read_text().splitlines() if "GuestLocal direct=" in line)
            measured=analyze(header+"\n"+native,log,pid)
            result["stalls"]=[r for r in measured["stalls"] if start[0]<r["frame"]<=end[0]]
            result["requests"]=[r for r in measured["requested_levels"] if start[0]<r[0]<=end[0]]
        with path(tag+".json").open("x",encoding="utf8") as out:json.dump(result,out,indent=2)
        print("End",end,"commands",len(actions),"changed",result["changed"],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("prefix")
    p.add_argument("--direction",choices=("right","left"),required=True)
    args=p.parse_args()
    probe(args.prefix,args.direction)
