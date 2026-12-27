"""Match a passive SurfaceFlinger capture to the same run's resource counters."""
import argparse
import csv
import json
from pathlib import Path
import re

from poco_frames import parse, interval_stats
from poco_progress import parse_table
from poco_trace_windows import display_pairs, display_gaps
from poco_workers import rows


def partition(pairs, marks):
    """Attribute each interval once, by presentation time, including boundary stalls."""
    if not pairs or len(marks)<2 or not marks[0]<=pairs[0][0]<pairs[-1][1]<=marks[-1]:
        raise ValueError("Missing bounds")
    if any(a>=b for a,b in zip(marks,marks[1:])) or any(
            a>=b or (i and pairs[i-1][1]!=a) for i,(a,b) in enumerate(pairs)):
        raise ValueError("Non-contiguous display data or invalid marks")
    groups=[[] for _ in marks[1:]]
    index=0
    for a,b in pairs:
        while b>marks[index+1]:
            index+=1
        groups[index].append(b-a)
    return groups


def activation(log,pid,tid,first,last,unit=2510):
    if unit not in (2471,2510,2540,2541):raise ValueError("Unexpected play profile")
    active=[]
    for t,line in rows(log,pid,"OriJobs"):
        if line.startswith("LogicCancel "):
            raise ValueError("Trial cancelled")
        if not line.startswith("PlayActive "):continue
        m=re.fullmatch(rf"PlayActive frame=(\d+) unit={unit}",line)
        if not m or t!=tid:raise ValueError("Wrong routine or thread")
        active.append(int(m[1]))
    if not active or active[0]>first or active[-1]<last or any(b-a!=120 for a,b in zip(active,active[1:])):
        raise ValueError("Missing confirmation of native activity")
    return [f for f in active if first-120<f<last+120]


def analyze(events,progress,log,pid,first,last,*,unit=2510):
    ns=[]
    stats=parse(events,pid,first,last,allow_input=True,intervals_ns=ns)
    if stats["scene"]!=299 or not stats["input_delta"]:
        raise ValueError("Expected scene 299 with input")
    active=activation(log,pid,stats["tid"],first,last,unit)
    pairs=display_pairs(events,first,last,ns)
    gaps=display_gaps(events,pairs)
    ticks={}
    pattern=rf"(\d+\.\d+)\s+{pid}\s+\d+ I OriNative: Live (\d+) \d+ (\d+) (\d+) (\d+) (\d+) "
    for event in events:
        for ts,f,pss,scene,bc7,keys in re.findall(pattern,event["data"]):
            f=int(f)
            if first<=f<=last:
                mark=(round(float(ts)*1e9),int(pss),int(scene),int(bc7),int(keys))
                if ticks.setdefault(f,mark)!=mark:raise ValueError("Repeated frame with differing samples")
    table=parse_table(progress)
    if not table:raise ValueError("Invalid progress data")
    samples=[{k:int(v) for k,v in r.items()} for r in csv.DictReader(table.splitlines())
             if first<=int(r["frames"])<=last]
    frames=[r["frames"] for r in samples]
    if frames!=sorted(ticks) or frames[0]!=first or frames[-1]!=last:
        raise ValueError("Missing progress sample")
    for r in samples:
        if (r["pss_kib"],r["requested_level"],r["bc7_blocks"],r["keys_consumed"])!=ticks[r["frames"]][1:]:
            raise ValueError("Progress and Live samples differ")
    marks=[ticks[f][0] for f in frames]
    windows=[]
    for a,b,group in zip(samples,samples[1:],partition(pairs,marks)):
        counts={k:b[k]-a[k] for k in ("scene_read_kib","bc7_blocks","keys_consumed")}
        if min(counts.values())<0:raise ValueError("Counter reset")
        windows.append(dict(first=a["frames"],last=b["frames"],**counts,
                            end_s=round((ticks[b["frames"]][0]-pairs[0][0])/1e9,4),
                            above_200_ms=sum(t>200000000 for t in group),
                            display=interval_stats(group) if group else None))
    return dict(stats=stats,active=active,windows=windows,gaps=gaps,
                timeline=[[round((b-pairs[0][0])/1e9,6),round((b-a)/1e6,4)] for a,b in pairs])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("capture","progress","log"):p.add_argument(name,type=Path)
    for name in ("pid","first","last"):p.add_argument(name,type=int)
    p.add_argument("--unit",type=int,choices=(2471,2510,2540,2541),default=2510)
    a=p.parse_args()
    report=analyze(list(map(json.loads,a.capture.read_text().splitlines())),
                   a.progress.read_text(encoding="utf-8-sig"),a.log.read_text(encoding="utf-8-sig"),
                   a.pid,a.first,a.last,unit=a.unit)
    dest=a.capture.with_suffix(".stream.json")
    dest.write_text(json.dumps(report,indent=2),encoding="utf8")
    print(dest,report["stats"]["fps"],"FPS,",len(report["gaps"]),"stalls")
