"""Validate the single-Draw trial on a single Unity host, with an independent presentation log."""
import argparse
import json
from pathlib import Path
import re
from statistics import mean
from poco_workers import rows


def analyze(jobs,graphics,pid):
    log=iter(rows(jobs,pid,"OriJobs"))
    host=None
    def take(name,keys):
        nonlocal host
        tid,line=next(log,(None,""))
        match=re.fullmatch(name+"".join(rf" {key}=(\d+)" for key in keys.split()),line)
        if not match or (host and tid!=host):raise ValueError("Invalid or missing "+name+" record: "+line)
        host=tid
        return dict(zip(keys.split(),map(int,match.groups())))
    first=take("DualStart","frame owner")
    start=first["frame"]
    if not start or start%120 or not first["owner"]:raise ValueError("Invalid trial start")
    times={}
    for tid,line in rows(graphics,pid,"OriTextures"):
        if line.startswith(("ActorMesh ","PresentProbe ")):raise ValueError("Concurrent probe")
        if not line.startswith("PresentTiming "):continue
        t={k:int(v) for k,v in re.findall(r"(\w+)=(\d+)",line)}
        frame=t["frame"]
        if tid!=host or frame in times:raise ValueError("Mismatched host or duplicate timing")
        times[frame]=t
    windows=[]
    for i,mode in enumerate((1,2,2,1),1):
        end=start+i*120
        w={}
        for slot in (0,11):
            row=take("DualCost","frame id ticks tail switches waits locks conditions yields signals draws eligible copies bytes max")
            if row.pop("frame")!=end or row.pop("id")!=slot:raise ValueError("Mixed windows or slots")
            if row["switches"]!=sum(row[k] for k in ("waits","locks","conditions","yields")):
                raise ValueError("Inconsistent switch counts")
            if (not row["ticks"] or row["tail"]>row["ticks"] or row["eligible"]>min(row["draws"],120)
                or (slot==0 and row["eligible"]) or row["max"]>row["bytes"]
                or row["bytes"]>row["max"]*row["copies"]):
                raise ValueError("Invalid worker totals")
            row.update(cpu_ms_frame=row["ticks"]/1200000,after_signal_ms_frame=row["tail"]/1200000)
            w[str(slot)]=row
        batch=take("DualBatch","frame mode sent shared ns drawNs")
        if batch["frame"]!=end or batch["mode"]!=mode or not 0<=batch["shared"]<=batch["sent"]<=w["11"]["eligible"]:
            raise ValueError("Invalid trial schedule")
        if (mode==1 and batch["sent"] or batch["ns"]>batch["drawNs"] or bool(batch["shared"])!=bool(batch["ns"])
            or (batch["drawNs"] and not batch["sent"])):
            raise ValueError("Unexpected overlap")
        t=times.get(end)
        if not t or t["samples"]!=120 or t["inspect"]:raise ValueError("No matching timing interval")
        cpu=(t["outsideCpuUs"]+t["presentCpuUs"])/1000
        if sum(r["cpu_ms_frame"] for r in w.values())>cpu+max(cpu*.03,.5):
            raise ValueError("Sum of worker CPU exceeds host CPU")
        windows.append(dict(workers=w,**batch,wall_ms_frame=(t["outsideUs"]+t["presentUs"])/1000,
                            host_cpu_ms_frame=cpu,overlap_us_frame=batch["ns"]/120000))
    if take("DualEnd","frame")["frame"]!=start+480 or next(log,None):
        raise ValueError("Incomplete or repeated trial")
    out=dict(pid=pid,host_tid=host,owner=first["owner"],start=start,frames=480,windows=windows)
    for mode,name in ((1,"reference"),(2,"trial")):
        ws=[w for w in windows if w["mode"]==mode]
        totals={k:sum(w[k] for w in ws) for k in ("sent","shared","ns","drawNs")}
        for key in ("wall_ms_frame","host_cpu_ms_frame","overlap_us_frame"):
            totals[key]=round(mean(w[key] for w in ws),5)
        for slot in ("0","11"):
            workers=[w["workers"][slot] for w in ws]
            stats={k:sum(w[k] for w in workers) for k in ("waits","switches","locks","yields","signals","conditions","draws","eligible","copies","bytes")}
            stats["max"]=max(w["max"] for w in workers)
            for key in ("cpu_ms_frame","after_signal_ms_frame"):
                stats[key]=round(mean(w[key] for w in workers),5)
            totals[slot]=stats
        out[name]=totals
    out["overlap_in_both_windows"]=all(w["shared"]>0 for w in windows if w["mode"]==2)
    return out


def with_display(report,native,events,*,control_intervals=None):
    """Keep SurfaceView intervals strictly within each condition, at unchanged input."""
    from poco_frames import parse
    pid=report["pid"]
    start=report["start"]
    stop=start+report["frames"]
    live={}
    rcpc=False
    for tid,line in rows(native,pid,"OriNative"):
        change=re.fullmatch(r"CopyTrial frame=(\d+) rcpc=(\d+)",line)
        if change and int(change[1])<=stop:
            if tid!=report["host_tid"]:raise ValueError("Wrong RCpc thread")
            if start<int(change[1]):raise ValueError("RCpc changed in trial")
            rcpc=change[2]=="1"
        if line.startswith("CopyTrial exit frame=") and rcpc and int(line.split("=")[-1])<=stop:
            raise ValueError("Exited RCpc during trial")
        match=re.fullmatch(r"Live (\d+) \d+ \d+ (\d+) (\d+) (\d+) \d+",line)
        if match and start<int(match[1])<stop:
            f,scene,bc7,keys=map(int,match.groups())
            if scene!=299:raise ValueError("Wrong scene")
            live[f]=(bc7,keys)
    if not rcpc or len(set(live.values()))!=1:raise ValueError("Unstable scene, controls or RCpc")
    result={}
    q=report["frames"]//4
    if not q or q%120 or q*4!=report["frames"]:raise ValueError("Invalid ABBA length")
    for label,a,b in (("first",0,q),("trial",q,3*q),("last",3*q,4*q),("all",0,4*q)):
        bounds=[f for f in live if start+a<f<start+b]
        if len(bounds)<2:raise ValueError("Not enough display samples for "+label)
        r=parse(events,pid,min(bounds),max(bounds),
                intervals_ns=control_intervals if label in ("first","last") else None)
        if (r["scene"]!=299 or r["tid"]!=report["host_tid"] or r["keys"]!=live[min(bounds)][1]):
            raise ValueError("Display/guest mismatch")
        result[label]=r
    return dict(report,display=result)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("prefix",type=Path)
    p.add_argument("pid",type=int)
    p.add_argument("--display",action="store_true",help="Check stable scene and match SurfaceFlinger data from PREFIXsf.jsonl")
    args=p.parse_args()
    def log(tag):return Path(str(args.prefix)+tag+".log").read_text(encoding="utf8")
    r=analyze(log("OriJobs"),log("OriTextures"),args.pid)
    if args.display:
        events=[json.loads(s) for s in Path(str(args.prefix)+"sf.jsonl").read_text(encoding="utf8").splitlines()]
        r=with_display(r,log("OriNative"),events)
    print(json.dumps(r,indent=2))
