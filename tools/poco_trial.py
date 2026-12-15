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


def analyze(path,pid,version,first_visible,commit):
    base=f"foreground-{version}-{pid}-"
    def read(key):
        return (path/(base+key)).read_text(encoding="utf8")
    native=read("OriNative.log")
    graphics=read("OriTextures.log")
    cost=read("OriUnwind.log")
    sf=[json.loads(s) for s in read("sf.jsonl").splitlines()]
    if (path/(base+"OriPerf.log")).exists() and "enabled=1" in read("OriPerf.log"):
        raise ValueError("Disable CPU sampling during benchmarking")
    with next(path.glob(f"gpu-work-{pid}-*.csv")).open() as f:
        gpu=list(csv.DictReader(f))
    rows={}
    for label,(lo,hi) in windows(native,first_visible).items():
        r=report(native,graphics,cost,gpu,pid,lo,hi)
        if r.get("inspection_enabled",True):raise ValueError("Inspected or incomplete window")
        r["display"]=parse(sf,pid,lo,hi)
        r["thread_cpu_ms"]=round(r["outside_cpu_ms"]+r["present_cpu_ms"],3)
        rows[label]=r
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
    a=p.parse_args()
    result=analyze(OUT,a.pid,a.version,a.first_visible,a.commit)
    (OUT/f"foreground-{a.version}-{a.pid}-abba.json").write_text(json.dumps(result,indent=2))
    for label,row in result["windows"].items():
        d=row["display"]
        print(label,d["first"],d["last"],d["fps"],d["low_1"],d["p99_ms"],row["thread_cpu_ms"],
              d.get("battery_deci_c"),row["gpu_work"]["gpu_active_percent"])
    print(result["combined"],result["fps_delta_percent"])
