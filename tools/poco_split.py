"""Keep actual CPU-overlap diagnostics separate from clean display trials."""
import argparse
import json
from pathlib import Path
import re
from statistics import mean
from poco_workers import rows
from poco_logic import analyze_display, by_frequency

COUNTERS="kicks resumes batches commands draws inline overlap distinct renderNs concurrentNs waitNs"


def analyze(jobs, graphics, perf, native, pid, events=None, *, idle_control=False):
    it=iter(rows(jobs,pid,"OriJobs"))
    host=None
    def take(name,fields):
        nonlocal host
        tid,line=next(it,(None,""))
        keys=fields.split()
        m=re.fullmatch(name+"".join(rf" {k}=(\d+)" for k in keys),line)
        if not m or (host and tid!=host):
            raise ValueError("Missing, reordered or invalid "+name)
        host=tid
        return dict(zip(keys,map(int,m.groups())))
    fields="frame owner main thread cost serial"
    if " minBatch=" in jobs:fields+=" minBatch"
    ready=" ready=" in jobs
    if ready:fields+=" ready"
    first=take("SplitStart",fields)
    if ready and (first.pop("ready")!=1 or first.get("minBatch")!=1):
        raise ValueError("Inconsistent readiness marker")
    counters=COUNTERS+(" late event" if ready else "")
    # The original 0.20.44 (f256072) predates the explicit marker.
    minimum=first.pop("minBatch",16)
    if minimum not in (1,16):raise ValueError("Unknown early batch threshold")
    start,owner,main,thread,cost,serial=first.values()
    if (start<=0 or start%120 or not owner or owner==main or host!=main
        or cost+serial>1 or bool(thread)==bool(serial) or thread==host):
        raise ValueError("Invalid trial identity or mode")
    if perf.strip():
        raise ValueError("Unexpected CPU profiler or worker timer")
    loaded=False
    surface=[]
    lives=[]
    for tid,line in rows(native,pid,"OriNative"):
        if line.startswith("GuestSurface request="):
            if loaded or tid!=host or line!="GuestSurface request=1280x720":
                raise ValueError("Unexpected surface or host")
            loaded=True
        m=re.fullmatch(r"Surface 0 nonblack=(\d+) frame=(\d+)",line)
        if m and start<int(m[2])<=start+1440:
            if not int(m[1]):raise ValueError("Black sample")
            surface.append(int(m[2]))
        m=re.fullmatch(r"Live (\d+) \d+ \d+ (-?\d+) (\d+) (\d+) -?\d+",line)
        if m and start<int(m[1])<start+1440:
            lives.append(tuple(map(int,m.groups())))
    if not loaded or not lives or len({r[1:] for r in lives})!=1 or lives[0][1]!=299:
        raise ValueError("Missing or unstable save")
    for points,limit in ((surface,125),([r[0] for r in lives],100)):
        frames=[start]+points+[start+1441]
        if any(not 0<b-a<=limit for a,b in zip(frames,frames[1:])):
            raise ValueError("Incomplete frame evidence")
    timings={}
    for tid,line in rows(graphics,pid,"OriTextures"):
        if line.startswith(("ActorMesh ","PresentProbe ")):raise ValueError("Other probe active")
        if not line.startswith("PresentTiming "):continue
        t={k:int(v) for k,v in re.findall(r"(\w+)=(\d+)",line)}
        if t["frame"] in timings or tid!=host:raise ValueError("Duplicate or mixed timing")
        timings[t["frame"]]=t
    windows=[]
    for i in range(12):
        w=take("SplitWindow","frame index mode "+counters)
        end=start+120*(i+1)
        fast=int(3<=i<9)
        if (w["frame"],w["index"],w["mode"])!=(end,i,1+fast):
            raise ValueError("Broken control schedule")
        if not fast and any(w[k] for k in counters.split()):
            raise ValueError("Work in control window")
        # A late resume can follow a published event even if the initial
        # signal found no waiting renderer. Each frame permits one resume.
        late=w.get("late",0)
        if (not w.get("event",0)<=late<=w["resumes"]<=120 or
            w["resumes"]-late>w["kicks"] or w["kicks"]>120 or
            w["overlap"]>w["resumes"] or w["distinct"]>w["resumes"] or
            w["commands"]>64*w["batches"] or w["commands"]<minimum*w["batches"] or
            w["draws"]>w["commands"] or w["concurrentNs"]>w["renderNs"] or
            bool(w["overlap"])!=bool(w["concurrentNs"])):
            raise ValueError("Inconsistent batch counts")
        if not cost and any(w[k] for k in ("overlap","distinct","renderNs","concurrentNs","waitNs")):
            raise ValueError("Counters active in clean test")
        if serial:
            if w["batches"] or w["commands"]:raise ValueError("Render thread active in order control")
        elif w["resumes"]>min(w["draws"],w["batches"]):
            raise ValueError("Missing handoff draws")
        t=timings.get(end)
        if not t or t["samples"]!=120 or t["inspect"]:raise ValueError("Missing presentation window")
        w["fast"]=fast
        w["host_cpu_ms_frame"]=(t["outsideCpuUs"]+t["presentCpuUs"])/1000
        w["wall_ms_frame"]=(t["outsideUs"]+t["presentUs"])/1000
        windows.append(w)
    if take("SplitEnd","frame")["frame"]!=start+1440 or next(it,None):
        raise ValueError("Cancelled, incomplete or repeated run")
    r=dict(pid=pid,host_tid=host,owner=owner,thread=thread,diagnostic=bool(cost),
           order_only=bool(serial),start=start,frames=1440,windows=windows)
    for name,active in (("reference",0),("trial",1)):
        group=[w for w in windows if w["fast"]==active]
        summary={k:sum(w[k] for w in group) for k in counters.split()}
        for k in ("host_cpu_ms_frame","wall_ms_frame"):
            summary[k]=round(mean(w[k] for w in group),5)
        r[name]=summary
    trial=r["trial"]
    r["min_batch"]=minimum
    r["render_offloaded"]=bool(trial["batches"])
    if idle_control:
        # Report only the overhead of an attempted handoff. Never let an
        # empty trial pass as a test of rendering on a second thread.
        if (cost or serial or not trial["inline"] or not trial["kicks"] or
            any(trial[k] for k in ("resumes","batches","commands","draws"))):
            raise ValueError("Not a clean run with an idle renderer")
    elif not trial["resumes"]:raise ValueError("No 0 to 11 to 0 handoffs in trial")
    if cost:
        r["concurrent_cpu_lower_ms_frame"]=round(r["trial"]["concurrentNs"]/720e6,6)
        r["worker_measured_cpu_ms_frame"]=round(r["trial"]["renderNs"]/720e6,6)
    switches=[]
    for tid,line in rows(native,pid,"OriNative"):
        change=re.fullmatch(r"CopyTrial frame=(\d+) rcpc=(\d+)",line)
        if change and int(change[1])<=start+1440:
            if tid!=host or int(change[1])>start:raise ValueError("RCpc changed")
            switches.append(int(change[2]))
        if line.startswith("CopyTrial exit frame=") and int(line.split("=")[1])<=start+1440:
            switches.clear()
    if switches!=[1]:raise ValueError("Missing RCpc activation")
    if not cost:
        if not events:raise ValueError("Clean FPS requires SurfaceFlinger")
        r=analyze_display(r,native,events)
        r["frequency_check"]=by_frequency(r,events)
    return r


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("prefix")
    p.add_argument("pid",type=int)
    p.add_argument("--idle-control",action="store_true",help="Only measure overhead if no batch ran")
    args=p.parse_args()
    def read(tag):return Path(args.prefix+tag+".log").read_text(encoding="utf8")
    sf=Path(args.prefix+"sf.jsonl")
    events=[json.loads(line) for line in sf.read_text(encoding="utf8").splitlines()] if sf.exists() else None
    print(json.dumps(analyze(read("OriJobs"),read("OriTextures"),read("OriPerf"),
                             read("OriNative"),args.pid,events,idle_control=args.idle_control),indent=2))
