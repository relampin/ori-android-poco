"""Evaluate a reference / trial / trial / reference sequence in one Android process."""
from pathlib import Path
import argparse
import csv
import json
import re
from poco_frames import parse
from poco_timing import report
from poco_gpu_work import OUT


def windows(native,first_visible,level=299):
    start=re.findall(r"CopyTrial start=(\d+) on=(\d+) off=(\d+)",native)
    if len(start)!=1:raise ValueError("Missing or repeated scene entry")
    origin,on,off=map(int,start[0])
    if on-origin!=1800 or off-on!=1200:raise ValueError("Unexpected trial boundaries")
    if first_visible<origin or first_visible>=on:raise ValueError("Confirm scene before A1")
    switches=[tuple(map(int,pair)) for pair in re.findall(r"CopyTrial frame=(\d+) rcpc=(\d+)",native)]
    if switches!=[(on,1),(off,0)]:raise ValueError("Incomplete or unexpected switches")
    if "CopyTrial exit" in native:raise ValueError("Exited the scene early")
    live=[tuple(map(int,fields)) for fields in re.findall(
        r"OriNative: Live (\d+) \d+ \d+ (\d+) \d+ (\d+)",native)]
    # Avoid windows crossing the switch. Do not cherry-pick by frame time.
    mid=(on+off)//2
    regions=[("A1",max(first_visible,on-600),on-10),("B1",on+10,mid),
             ("B2",mid,off-10),("A2",off+10,off+600)]
    if not live or live[-1][0]<off+600:raise ValueError("Need at least 600 frames after the last switch")
    selected=[(f,l,k) for f,l,k in live if regions[0][1]<=f<=regions[-1][2]]
    if not selected or any(l!=level or k!=selected[0][2] for f,l,k in selected):
        raise ValueError("Scene or input changed, not a stationary trial")
    result={}
    for name,lo,hi in regions:
        frames=[f for f,l,k in selected if lo<=f<=hi]
        if len(frames)<2 or frames[-1]-frames[0]<400:
            raise ValueError("Insufficient full intervals in "+name)
        result[name]=(frames[0],frames[-1])
    return result


def play_window(native,first_visible,level=299):
    start=re.findall(r"CopyPlay start=(\d+) (on|earliest)=(\d+)",native)
    if len(start)!=1 or "CopyTrial supported=1 run=2" not in native:
        raise ValueError("Missing play mode or repeated entry")
    origin,kind,minimum=start[0]
    origin,minimum=int(origin),int(minimum)
    if minimum-origin!=1200 or first_visible<origin:
        raise ValueError("Invalid scene boundary")
    switches=re.findall(r"CopyTrial frame=(\d+) rcpc=(\d+)",native)
    if not switches or switches[0][1]!="1":
        raise ValueError("Missing play switch")
    on=int(switches[0][0])
    if kind=="on" and on!=minimum:
        raise ValueError("Unexpected switch")
    if kind=="earliest":
        colors=re.findall(r"CopyPlay color=(\d+)",native)
        if len(colors)!=1 or not minimum<=int(colors[0])<=on:
            raise ValueError("Missing color confirmation")
    lo=max(on+40,first_visible+40)
    hi=lo+600
    if any(int(f)<=hi for f,_ in switches[1:]) or any(
            int(f)<=hi for f in re.findall(r"CopyTrial exit frame=(\d+)",native)):
        raise ValueError("Copy mode changed during measurement")
    live=[tuple(map(int,fields)) for fields in re.findall(
        r"OriNative: Live (\d+) \d+ \d+ (\d+) \d+ (\d+)",native)]
    selected=[(f,l,k) for f,l,k in live if lo<=f<=hi]
    if not live or live[-1][0]<hi or not selected or selected[-1][0]-selected[0][0]<500:
        raise ValueError("Need a full play window")
    if any(l!=level or k!=selected[0][2] for f,l,k in selected):
        raise ValueError("Scene or input changed")
    return {"play":(selected[0][0],selected[-1][0])}


def analyze(path,pid,version,first_visible,commit,play=False):
    base=f"foreground-{version}-{pid}-"
    def read(key):
        return (path/(base+key)).read_text(encoding="utf8")
    native=read("OriNative.log")
    graphics=read("OriTextures.log")
    cost=read("OriUnwind.log")
    if "PresentProbe " in graphics:raise ValueError("Disable the presentation probe during benchmarking")
    sf=[json.loads(s) for s in read("sf.jsonl").splitlines()]
    if (path/(base+"OriPerf.log")).exists() and "enabled=1" in read("OriPerf.log"):
        raise ValueError("Disable CPU sampling during benchmarking")
    with next(path.glob(f"gpu-work-{pid}-*.csv")).open() as f:
        gpu=list(csv.DictReader(f))
    rows={}
    select=play_window if play else windows
    for label,(lo,hi) in select(native,first_visible).items():
        r=report(native,graphics,cost,gpu,pid,lo,hi)
        if r.get("inspection_enabled",True):raise ValueError("Inspected or incomplete window")
        r["display"]=parse(sf,pid,lo,hi)
        r["thread_cpu_ms"]=round(r["outside_cpu_ms"]+r["present_cpu_ms"],3)
        rows[label]=r
    if play:
        return dict(version=version,commit=commit,pid=pid,windows=rows)
    means={}
    for letter in "AB":
        pair=[rows[letter+number] for number in "12"]
        seconds=sum(x["display"]["seconds"] for x in pair)
        frames=sum(x["display"]["intervals"] for x in pair)
        means[letter]=dict(seconds=round(seconds,4),intervals=frames,
                           fps=round(frames/seconds,3),mean_ms=round(seconds*1000/frames,3))
        for metric in ("thread_cpu_ms","outside_cpu_ms","present_ms","present_cpu_ms"):
            means[letter][metric]=round(sum(x[metric]*x["samples"] for x in pair)/sum(x["samples"] for x in pair),3)
    return dict(version=version,commit=commit,pid=pid,windows=rows,combined=means,
                fps_delta_percent=round(100*(means["B"]["fps"]/means["A"]["fps"]-1),2))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("version",type=int)
    p.add_argument("pid",type=int)
    p.add_argument("first_visible",type=int)
    p.add_argument("commit")
    p.add_argument("--play",action="store_true",help="Measure a fresh launch with automatic activation")
    a=p.parse_args()
    result=analyze(OUT,a.pid,a.version,a.first_visible,a.commit,a.play)
    label="play" if a.play else "abba"
    (OUT/f"foreground-{a.version}-{a.pid}-{label}.json").write_text(json.dumps(result,indent=2))
    for label,row in result["windows"].items():
        d=row["display"]
        print(label,d["first"],d["last"],d["fps"],d["low_1"],d["p99_ms"],row["thread_cpu_ms"],
              d.get("battery_deci_c"),row["gpu_work"]["gpu_active_percent"])
    if not a.play:print(result["combined"],result["fps_delta_percent"])
