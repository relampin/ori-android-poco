"""Audit one opt-in copy ABBA. Host CPU excludes helper threads. No extrapolation to FPS."""
import argparse
import json
from pathlib import Path
import re
from statistics import mean
from poco_workers import rows

PLAN=(1,1,2,2,2,2,1,1)


def analyze(jobs,graphics,pid):
    records=iter(rows(jobs,pid,"OriJobs"))
    tid=None

    def take(pattern):
        nonlocal tid
        thread,line=next(records,(None,""))
        match=re.fullmatch(pattern,line)
        if not match or (tid is not None and tid!=thread):
            raise ValueError("Unexpected job record or host thread: "+line)
        tid=thread
        return match

    lanes=int(take(r"Pool copy=([1-4])")[1])
    times={}
    for host,line in rows(graphics,pid,"OriTextures"):
        if line.startswith(("PresentProbe ","ActorMesh ")):raise ValueError("Other probes active")
        if line.startswith("PresentTiming "):
            values={k:int(v) for k,v in re.findall(r"(\w+)=(\d+)",line)}
            f=values["frame"]
            if f in times or host!=tid:raise ValueError("Duplicate timing or wrong thread")
            times[f]=values
    windows=[]
    end=None
    for i,mode in enumerate(PLAN):
        first=int(take(rf"Begin frame=(\d+) window={i} mode={mode}")[1])
        if not first or first%120 or (end is not None and first!=end):
            raise ValueError("Nonconsecutive windows")
        end=first+120
        m=take(rf"Batch frame={end} window={i} mode={mode} calls=(\d+) large=(\d+) rejected=(\d+) "
               r"ran=(\d+) active=(\d+) cpus=([0-9a-f]+) bytes=(\d+) eligible=(\d+) scheduled=(\d+)")
        calls,large,rejected,ran,active,mask,total,eligible,scheduled=(
            int(x,16 if j==5 else 10) for j,x in enumerate(m.groups()))
        valid=large-rejected
        if not 0<=ran<=valid<=large<=calls or active>lanes:
            raise ValueError("Inconsistent job counts")
        if total%16 or eligible%16 or not valid*524288<=eligible<=valid*1048560 or eligible>total:
            raise ValueError("Invalid byte counts")
        if ran!=(valid if mode==2 and lanes>1 else 0) or bool(active)!=bool(ran):
            raise ValueError("Unexpected treatment")
        if scheduled!=(eligible-16*ran if ran else 0) or (not ran and mask):
            raise ValueError("Unexpected scheduled bytes")
        t=times.get(end)
        if not t or t["samples"]!=120 or t["inspect"]:raise ValueError("No matching timing")
        windows.append(dict(first=first,last=end,mode=mode,calls=calls,large=large,rejected=rejected,
                            ran=ran,peak_active=active,cpu_mask=hex(mask),total_bytes=total,
                            eligible=eligible,scheduled=scheduled,
                            host_cpu_ms=(t["outsideCpuUs"]+t["presentCpuUs"])/1000,
                            wall_ms=(t["outsideUs"]+t["presentUs"])/1000))
    take(rf"Complete frame={end}")
    if next(records,None):raise ValueError("Extra job records")
    result=dict(pid=pid,tid=tid,lanes=lanes,frames=len(windows)*120,windows=windows)
    for mode,label in ((1,"reference"),(2,"treatment")):
        ws=[w for w in windows if w["mode"]==mode]
        totals={k:sum(w[k] for w in ws) for k in ("calls","large","rejected","ran","total_bytes","eligible","scheduled")}
        for key in ("host_cpu_ms","wall_ms"):
            totals[key]=round(mean(w[key] for w in ws),4)
        result[label]=dict(totals,peak_active=max(w["peak_active"] for w in ws))
    result["parallel_in_every_treatment_window"]=all(
        w["peak_active"]>=2 for w in windows if w["mode"]==2)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("prefix",type=Path)
    p.add_argument("pid",type=int)
    a=p.parse_args()
    def log(tag):return Path(str(a.prefix)+tag+".log").read_text(encoding="utf8")
    print(json.dumps(analyze(log("OriJobs"),log("OriTextures"),a.pid),indent=2))


if __name__=="__main__":main()
