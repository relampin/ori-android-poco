"""Correlate 0.20.50 scene requests, reads, Present and per-thread stalls.
FrameIO records only changes, slow frames and reads of at least 1 MiB.
It must never be used to estimate average FPS or the total volume of reads.
"""
import argparse
import json
from pathlib import Path
import re
from poco_workers import rows


def display_stalls(events,pid,first,last):
    """Only consecutive stamps seen together on the same SurfaceView.
    No interpolation across missing samples, scene boundaries or pauses.
    """
    from poco_frames import PENDING
    from poco_trace_windows import display_gaps
    identities={(r["pid"],r["tid"],r["layer"]) for r in events}
    if len(identities)!=1 or next(iter(identities))[0]!=pid:
        raise ValueError("Missing or mixed display traces")
    bounds=[]
    pairs=set()
    for row in events:
        head,body=row["data"].replace("\r","").split("\nTimes\n")
        for stamp,f in re.findall(r"(\d+\.\d+)\s+\d+\s+\d+ I OriNative: Live (\d+) ",head):
            if first<=int(f)<=last:bounds.append(round(float(stamp)*1e9))
        times=sorted({int(t) for t in re.findall(r"(?m)^\d+\s+(\d+)\s+\d+$",body.split("\nTask\n")[0])
                      if 0<int(t)<PENDING})
        pairs.update(zip(times,times[1:]))
    if len(set(bounds))<2:raise ValueError("Insufficient display bounds")
    lo,hi=min(bounds),max(bounds)
    intervals=sorted((a,b) for a,b in pairs if lo<=a<b<=hi)
    if not intervals:raise ValueError("Missing display intervals")
    gaps=display_gaps(events,intervals)
    a,b=max(intervals,key=lambda x:x[1]-x[0])
    return dict(intervals=len(intervals),max_ms=round((b-a)/1e6,3),start_ns=a,end_ns=b,
                gaps=gaps,disjoint=sum(y[0]!=x[1] for x,y in zip(intervals,intervals[1:])))


def analyze(native,perf,pid):
    context=None
    samples={}
    hints=[]
    loads=[]
    for tid,msg in rows(native,pid,"OriNative"):
        if msg.startswith("GuestLocal "):
            m=re.fullmatch(r"GuestLocal direct=1 stream=([01]) ready=([01]) timing=([01])",msg)
            if context or not m or m[1]!=m[2]:raise ValueError("Missing or duplicate context")
            context=(tid,int(m[1]),int(m[3]))
        if not msg.startswith(("FrameIO ","StreamHints ")):continue
        if not context or tid!=context[0]:raise ValueError("Mixed thread")
        row={k:int(v) for k,v in re.findall(r"(\w+)=(-?\d+)",msg)}
        f=row["frame"]
        if msg.startswith("StreamHints "):
            if (not context[1] or row["ok"]+row["failed"]>row["queued"] or
                    (hints and (f<=hints[-1]["frame"] or row["queued"]<hints[-1]["queued"]))):
                raise ValueError("Invalid hint counters")
            hints.append(row)
            continue
        if not context[2] or row["invalid"] or (samples and f<=next(reversed(samples))):
            raise ValueError("Missing or unordered timing")
        if any(row[k]<0 for k in ("wallUs","reads","bytes","readUs","presentUs")):
            raise ValueError("Negative time")
        if row["changed"]:loads.append((f,row["level"]))
        samples[f]=row
    if not context:raise ValueError("Missing GuestLocal")
    slow={}
    for tid,msg in rows(perf,pid,"OriPerf"):
        if not context[2] or tid!=context[0]:raise ValueError("Unexpected CPU probe")
        if not msg.startswith("SlowFrame "):continue
        row={k:int(v) for k,v in re.findall(r"(\w+)=(-?\d+)",msg)}
        f=row["frame"]
        if f in slow:raise ValueError("Duplicate slow frame")
        slow[f]={k:row[k] for k in ("cpuUs","logicUs","renderUs","minor","major","voluntary","forced")}
    if context[2] and not samples:raise ValueError("No diagnostic frames")
    stalls=[dict(r,thread=slow.get(f)) for f,r in samples.items() if r["wallUs"]>=200000]
    return dict(pid=pid,host=context[0],timed=bool(context[2]),requested_levels=loads,
                hints_enabled=bool(context[1]),last_hint=hints[-1] if hints else None,
                frames_logged=len(samples),stalls=stalls if context[2] else None,
                slow_without_io=sorted(slow.keys()-samples.keys()))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("prefix")
    p.add_argument("pid",type=int)
    args=p.parse_args()
    def read(tag):return Path(args.prefix+tag+".log").read_text(encoding="utf8")
    r=analyze(read("OriNative"),read("OriPerf"),args.pid)
    print(json.dumps(r,indent=2))
