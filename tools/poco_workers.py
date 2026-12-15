"""Account for translated workers by CPU time. This is a diagnostic, never a clean FPS run."""
from collections import Counter
import argparse
import json
from pathlib import Path
import re


def rows(text,pid,tag):
    line=re.compile(rf"^\S+ \S+\s+(\d+)\s+(\d+) I {tag}\s*:\s*(.*)$")
    for record in text.splitlines():
        match=line.match(record)
        if not match:
            continue
        if int(match[1])!=pid:
            raise ValueError("Mixed PIDs")
        yield int(match[2]),match[3]


def analyze(perf,graphics,pid,first=0,last=2**32):
    if first>=last:
        raise ValueError("Invalid frame range")
    times={}
    for tid,line in rows(graphics,pid,"OriTextures"):
        if line.startswith(("PresentProbe ","ActorMesh ")):
            raise ValueError("Disable other probes")
        if line.startswith("PresentTiming "):
            fields={k:int(v) for k,v in re.findall(r"(\w+)=(\d+)",line)}
            if fields["frame"] in times:
                raise ValueError("Duplicate CPU window")
            times[fields["frame"]]=(tid,fields)
    tid=None
    current={}
    windows=[]
    totals=Counter()
    counts=Counter()
    presents=Counter()
    previous=0
    for thread,line in rows(perf,pid,"OriPerf"):
        if line=="WorkerTimer enabled=1":
            if tid is not None:raise ValueError("Repeated worker activation")
            tid=thread
        if line.startswith("CpuTimer ") and "enabled=1" in line:
            raise ValueError("Sampling profiler is active")
        if not line.startswith(("WorkerCost ","WorkerEnd ")):continue
        if tid!=thread:raise ValueError("Unexpected host thread")
        row=re.fullmatch(r"WorkerCost frame=(\d+) id=(\d+) tid=(\d+) ticks=(\d+) switches=(\d+) presents=(\d+)",line)
        if row:
            f,slot,generation,ticks,exits,frames=map(int,row.groups())
            key=f"{slot}/{generation}"
            if key in current or slot>=41:raise ValueError("Invalid worker or duplicate generation")
            current[key]=(f,ticks,exits,frames)
            continue
        end=re.fullmatch(r"WorkerEnd frame=(\d+) frames=(\d+) ticks=(\d+) switches=(\d+) rows=(\d+) error=(\d+)",line)
        if not end:raise ValueError("Malformed worker report")
        f,n,ticks,switches,num,error=map(int,end.groups())
        if error or n!=120 or f%120 or not ticks or f<=previous or f-previous<n:
            raise ValueError("Incomplete, overlapping or invalid interval")
        previous=f
        if num!=len(current) or any(item[0]!=f for item in current.values()):
            raise ValueError("Missing or mixed worker rows")
        if [sum(item[i] for item in current.values()) for i in (1,2,3)]!=[ticks,switches,n]:
            raise ValueError("Worker totals disagree")
        if f-n>=first and f<=last:
            if f not in times:raise ValueError("Missing independent CPU counter")
            host,m=times[f]
            if host!=tid or m["samples"]!=n or m["inspect"]:
                raise ValueError("Unmatched presentation interval")
            expected=(m["presentCpuUs"]+m["outsideCpuUs"])/1000
            measured=ticks/10000/n
            if not expected or abs(measured-expected)>max(0.5,expected*.03):
                raise ValueError("CPU totals differ by more than 3% and 0.5 ms/frame")
            for k,(_,v,s,p) in current.items():
                totals[k]+=v
                counts[k]+=s
                presents[k]+=p
            windows.append(dict(last=f,measured_ms=round(measured,4),counter_ms=round(expected,4),
                                switches=switches,rows=num))
        current.clear()
    if current or not windows:raise ValueError("No complete worker data or dangling rows")
    frames=len(windows)*120
    total=sum(totals.values())
    workers=[dict(slot_tid=k,cpu_ms_frame=round(t/10000/frames,5),
                  cpu_pct=round(100*t/total,3),switches=counts[k],presents=presents[k])
             for k,t in totals.most_common()]
    return dict(pid=pid,host_tid=tid,frames=frames,active_workers=len(workers),
                cpu_ms_frame=round(total/10000/frames,4),windows=windows,workers=workers)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("prefix",type=Path)
    p.add_argument("pid",type=int)
    p.add_argument("--first",type=int,default=0)
    p.add_argument("--last",type=int,default=2**32)
    a=p.parse_args()
    def log(name):return Path(str(a.prefix)+name+".log").read_text(encoding="utf8")
    r=analyze(log("OriPerf"),log("OriTextures"),a.pid,a.first,a.last)
    print(json.dumps(r,indent=2))
