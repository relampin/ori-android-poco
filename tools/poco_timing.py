"""Compare a single stable scene across foreground runs. Frame bounds are inclusive.

Example command from the project root
    python tools/poco_timing.py 215 7625 5724 6391 --gpu build/managed/device-runs/gpu-work-7625-1797282468.csv
The GPU service and the app report on different schedules. Keep the times
separate and prefer windows of a minute or longer in the same scene.
"""
import argparse
import csv
from datetime import datetime
import json
from pathlib import Path
import re
from poco_gpu_work import OUT, summary

def idle_window(native,pid,first,last,seconds):
    """Find the first uninterrupted run after a confirmed visible frame.

    The final Live field is a historical maximum. Only Surface reports
    describe current pixels. A user still has to verify the scene visually.
    """
    if seconds<=0:raise ValueError("Expected positive duration")
    line=re.compile(rf"(\d\d-\d\d \d\d:\d\d:\d\d\.\d+)\s+{pid}\s+\d+ I OriNative: (.+)")
    visible=False
    start=None
    for stamp,payload in line.findall(native):
        surface=re.fullmatch(r"Surface 0 nonblack=(\d+) frame=(\d+)",payload.strip())
        if surface:
            if first<=int(surface[2])<=last:
                visible=int(surface[1])>0
                if not visible:start=None
            continue
        live=re.fullmatch(r"Live (\d+) \d+ \d+ (\d+) \d+ (\d+) \d+",payload.strip())
        if not visible or not live:continue
        frame,level,keys=map(int,live.groups())
        if not first<=frame<=last:continue
        now=datetime.strptime("2000-"+stamp,"%Y-%m-%d %H:%M:%S.%f")
        if start and start[2]!=level:
            start=None
            visible=False
            continue
        if not start or keys!=start[3]:
            start=(frame,now,level,keys)
        if (now-start[1]).total_seconds()>=seconds:
            return start[0],frame,keys
    raise ValueError("No complete visible window with a constant input counter")


def report(native,graphics,cost,gpu,pid,first,last):
    pattern=rf"(\d\d-\d\d \d\d:\d\d:\d\d\.\d+)\s+{pid}\s+\d+ I OriNative: Live (\d+) \d+ \d+ (\d+)"
    live=[(int(f),datetime.strptime("2000-"+t,"%Y-%m-%d %H:%M:%S.%f"),int(l))
          for t,f,l in re.findall(pattern,native) if first<=int(f)<=last]
    if len(live)<2 or len({row[2] for row in live})!=1:
        raise ValueError("Select one stable scene with at least two samples")
    if any(a[0]>b[0] or a[1]>=b[1] for a,b in zip(live,live[1:])):
        raise ValueError("Frame counter reset or nonmonotonic clock")
    first,start,level=live[0]
    last,end,_=live[-1]
    seconds=(end-start).total_seconds()
    out=dict(pid=pid,level=level,from_frame=first,to_frame=last,seconds=seconds,
             mean_fps=round((last-first)/seconds,2))
    # The actor diagnostics are enabled once for the lifetime of the process.
    # They use readbacks independently of the full render-pass inspection flag.
    out["actor_probe_enabled"]=bool(re.search(
        rf"(?:^|\s{pid}\s+\d+ I OriTextures:\s+)Actor(?:Window|Mesh) frame=",graphics,re.M))
    def windows(text,label,key):
        result=[]
        previous=first
        for line in text.splitlines():
            if label+" " not in line:continue
            row={k:int(v) for k,v in re.findall(r"(\w+)=(\d+)",line)}
            if row["frame"]-row[key]<first or row["frame"]>last:continue
            if not row[key] or row["frame"]-row[key]<previous:
                raise ValueError("Overlapping or empty timing windows")
            result.append(row)
            previous=row["frame"]
        return result
    groups=windows(graphics,"PresentTiming","samples")
    if groups:
        samples=sum(w["samples"] for w in groups)
        out["samples"]=samples
        out["inspection_enabled"]=out["actor_probe_enabled"] or any(w["inspect"] for w in groups)
        for field,name in [("presentUs","present_ms"),("outsideUs","outside_ms"),
                           ("presentCpuUs","present_cpu_ms"),("outsideCpuUs","outside_cpu_ms")]:
            out[name]=round(sum(w[field]*w["samples"] for w in groups)/samples/1000,3)
    costs=windows(cost,"CpuCost","frames")
    if costs:
        frames=sum(w["frames"] for w in costs)
        out.update(cpu_cost_frames=frames,eh_count=sum(w["eh"] for w in costs),
                   eh_skipped=sum(w["skipped"] for w in costs),
                   eh_cpu_ms_per_frame=round(sum(w["ehCpuUs"] for w in costs)/frames/1000,5),
                   sleep_ms_per_frame=round(sum(w["sleepUs"] for w in costs)/frames/1000,5))
    if gpu:
        rows=[r for r in gpu if first<=int(r["frame"])<=last]
        if any(int(r["pid"])!=pid or int(r.get("level",level))!=level for r in rows):
            raise ValueError("Mismatched GPU process or scene")
        out["gpu_work"]=summary(rows)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("version","pid","first","last"):p.add_argument(key,type=int)
    p.add_argument("--gpu",type=Path)
    p.add_argument("--idle-seconds",type=float,help="Require a visible Surface sample and unchanged input counter")
    args=p.parse_args()
    def log(tag):
        f=OUT/f"foreground-{args.version}-{args.pid}-{tag}.log"
        return f.read_text(encoding="utf8")
    gpu=[]
    if args.gpu:
        with args.gpu.open(encoding="utf8") as f:gpu=list(csv.DictReader(f))
        if not gpu:raise ValueError("Empty GPU log")
    native=log("OriNative")
    first,last=args.first,args.last
    if args.idle_seconds is not None:
        first,last,keys=idle_window(native,args.pid,first,last,args.idle_seconds)
    result=report(native,log("OriTextures"),log("OriUnwind"),gpu,args.pid,first,last)
    if args.idle_seconds is not None:
        result.update(keys_start=keys,keys_end=keys)
    print(json.dumps(result,indent=2))

if __name__=="__main__":main()
