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


def state(log,pid,tid,unit,first,initial_keys,count):
    # Read-only checks before every action. Stop on user input, another
    # scene, inactive variant, a black sample or a change of presenter.
    played=[]
    latest=None
    for worker,msg in rows(log,pid,"OriJobs"):
        if msg.startswith("LogicCancel "):raise ValueError("Variant cancelled")
        m=re.fullmatch(r"Play(Start|Active) frame=(\d+) unit=(\d+)",msg)
        if m:
            if (not played and m[1]!="Start"):raise ValueError("Play start not observed")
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


def measure(prefix):
    def path(suffix):return Path(prefix+suffix)
    report=json.loads(path("conditions.json").read_text(encoding="utf8"))
    pid,tid,unit=report["pid"],report["host_tid"],report["unit"]
    if report["diagnostic"] or unit not in (2462,2463) or not all(isinstance(v,int) and v>0 for v in (pid,tid)):
        raise ValueError("Expected a clean combined run")
    keys=report["display"]["all"]["keys"]
    if keys!=4 or report["frames"]!=1440:raise ValueError("Unexpected initial state")
    first=report["start"]+1560
    phone,info=device()
    if info["model"]!="2311DRK48I" or phone("shell","wm size")!="Physical size: 1220x2712":
        raise ValueError("Unexpected screen")
    serial=phone("get-serialno")
    def status():
        guard(phone("shell",f"""pidof {PACKAGE}
dumpsys window policy | grep showing= | head -1
dumpsys battery | grep 'temperature:'
dumpsys thermalservice | grep 'Thermal Status:' | head -1
dumpsys window | grep -E 'mCurrentFocus|mHoldScreenWindow'"""),pid)
    def check(n):
        log=phone("shell",f"logcat -d --pid={pid} -v threadtime -s OriNative:I OriJobs:I | "
                   "grep -E 'PlayStart |PlayActive |LogicCancel |Live |Surface 0 nonblack=0 '")
        event=state(log,pid,tid,unit,first,keys,n)
        status()
        return event
    check(0)
    stop=Event()
    data=path("movement.jsonl")
    with ThreadPoolExecutor(max_workers=1) as pool:
        running=pool.submit(collect,serial,pid,tid,data,105,stop=stop)
        try:
            time.sleep(5)
            (start,_),_=check(0)
            t0=time.monotonic()
            if not data.exists() or not data.stat().st_size:raise ValueError("Missing display data")
            for i,(x,y,ms) in enumerate(CYCLE*4):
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
                    f'then input swipe {x} {y} {x} {y} {ms} && echo OK; fi')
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
    if result["input_delta"]!=16 or result["tid"]!=tid or result["scene"]!=299:
        raise ValueError("Route mismatch")
    result.update(unit=unit,activation=activation,above_200_ms=sum(x>200_000_000 for x in measured))
    with path("movement.json").open("x",encoding="utf8") as f:json.dump(result,f,indent=2)
    print(json.dumps(result))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix",help="File prefix of the current logicduoplay or logictrioplay run")
    measure(parser.parse_args().prefix)
