"""Compare a single logic candidate. Keep worker attribution separate from clean FPS."""
import argparse
import json
from pathlib import Path
import re
from statistics import mean

from poco_dual import with_display
from poco_workers import rows, analyze as worker_times


def analyze(jobs,graphics,perf,pid):
    records=iter(rows(jobs,pid,"OriJobs"))
    host=None

    def take(name,fields):
        nonlocal host
        tid,line=next(records,(None,""))
        keys=fields.split()
        m=re.fullmatch(name+"".join(rf" {k}=(\d+)" for k in keys),line)
        if not m or (host and tid!=host):raise ValueError("Missing or mismatched "+name)
        host=tid
        return dict(zip(keys,map(int,m.groups())))

    head=take("LogicStart","frame unit details owner")
    start,unit,details,owner=head.values()
    if (not start or start%120 or unit not in (330,426) or details not in (0,1)
            or not owner):raise ValueError("Invalid start")
    for tid,line in rows(perf,pid,"OriPerf"):
        if ("enabled=1" in line or line.startswith(("WorkerCost ","WorkerEnd "))) and (
                not details or tid!=host or not line.startswith("Worker")):
            raise ValueError("Concurrent or unexpected profiler")
    timings={}
    for tid,line in rows(graphics,pid,"OriTextures"):
        if line.startswith(("ActorMesh ","PresentProbe ")):raise ValueError("Concurrent graphics probe")
        if not line.startswith("PresentTiming "):continue
        data={k:int(v) for k,v in re.findall(r"(\w+)=(\d+)",line)}
        f=data["frame"]
        if tid!=host or f in timings:raise ValueError("Mismatched or duplicate timing")
        timings[f]=data

    windows=[]
    for i in range(12):
        end=start+120*(i+1)
        w=take("LogicWindow","frame index fast calls items small used")
        if (w["frame"],w["index"],w["fast"])!=(end,i,int(3<=i<9)):
            raise ValueError("Broken schedule")
        n=w["calls"]
        if (bool(n)!=bool(details) or w["used"]!=n*w["fast"] or w["small"]>n
                or w["items"]<4*n-3*w["small"] or (w["small"]==n and w["items"]>3*n)):
            raise ValueError("Invalid or absent call counts")
        m=timings.get(end)
        if not m or m["samples"]!=120 or m["inspect"]:raise ValueError("Missing matching PresentTiming")
        w["wall_ms_frame"]=(m["outsideUs"]+m["presentUs"])/1000
        w["host_cpu_ms_frame"]=(m["outsideCpuUs"]+m["presentCpuUs"])/1000
        if min(w["wall_ms_frame"],w["host_cpu_ms_frame"])<=0:raise ValueError("Missing time")
        windows.append(w)
    if take("LogicEnd","frame unit")!=dict(frame=start+1440,unit=unit) or next(records,None):
        raise ValueError("Incomplete or repeated trial")
    report=dict(pid=pid,host_tid=host,start=start,unit=unit,frames=1440,owner=owner,
                diagnostic=bool(details),windows=windows)
    identity=None
    for index,w in enumerate(windows):
        if not details:break
        end=w["frame"]
        costs=worker_times(perf,graphics,pid,end-120,end)
        if costs["frames"]!=120 or costs["host_tid"]!=host:raise ValueError("Worker window mismatch")
        logic=[r for r in costs["workers"] if r["slot_tid"].startswith("0/")]
        present=[r["slot_tid"] for r in costs["workers"] if r["presents"]]
        if len(logic)!=1 or present!=[f"11/{owner}"]:raise ValueError("Unexpected worker generation")
        if not index:identity=logic[0]["slot_tid"]
        if identity!=logic[0]["slot_tid"]:raise ValueError("Recycled worker")
        w["logic_cpu_ms_frame"]=logic[0]["cpu_ms_frame"]
    if details:report["logic_worker"]=identity
    for name,group in (("first",windows[:3]),("trial",windows[3:9]),("last",windows[9:]),
                       ("reference",windows[:3]+windows[9:])):
        stats={key:round(mean(w[key] for w in group),5) for key in group[0] if key.endswith("_ms_frame")}
        if details:
            stats.update({key:sum(w[key] for w in group) for key in ("calls","small","items","used")})
        report[name]=stats
    report["savings_ms_frame"]={k:round(report["reference"][k]-report["trial"][k],5)
                                 for k in report["trial"] if k.endswith("_ms_frame")}
    return report


def analyze_display(report,native,events):
    if report["diagnostic"]:raise ValueError("Worker timer active, rerun without cost for FPS")
    out=with_display(report,native,events)
    d=out["display"]
    controls=[d[k] for k in ("first","last")]
    out["reference_fps"]=round(sum(w["intervals"] for w in controls)/sum(w["seconds"] for w in controls),3)
    out["trial_faster_than_both"]=all(d["trial"]["fps"]>w["fps"] for w in controls)
    return out


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix",type=Path)
    parser.add_argument("pid",type=int)
    args=parser.parse_args()
    def read(suffix):return Path(str(args.prefix)+suffix).read_text(encoding="utf8")
    report=analyze(read("OriJobs.log"),read("OriTextures.log"),read("OriPerf.log"),args.pid)
    if not report["diagnostic"]:
        events=[json.loads(line) for line in read("sf.jsonl").splitlines()]
        report=analyze_display(report,read("OriNative.log"),events)
    print(json.dumps(report,indent=2))
