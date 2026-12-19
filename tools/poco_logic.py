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
    if (not start or start%120 or unit not in (323,330,426,610,1426,1330,2462,2463,2470,2480,2490,2491,2510) or details not in (0,1)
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

    counters=('calls bytes alias eligible prefix foreignSrc foreignDst mapped ran' if unit==610 else 'calls items small used')
    if unit==323:counters="calls eligible ran"
    if unit==1426:counters="calls used ran"
    if unit==1330:counters="calls large eligible prefix ran"
    record_name={323:"ScanWindow",610:"PrepWindow",1426:"PairWindow",1330:"BlockWindow"}.get(unit,"LogicWindow")
    if unit in (2462,2463):
        if details:raise ValueError("Combined trials require unmetered workers")
        record_name="CombinedWindow"
        counters="pair render block"
    if unit==2470:
        record_name="MainWindow"
        counters="pair render main"
    if unit==2480:
        record_name="WideWindow"
        counters="pair render main modules"
    if unit in (2490,2491,2510):
        record_name="RenderWindow"
        counters="pair render main modules cs slices concurrent csNs overlapNs"
    windows=[]
    for i in range(12):
        end=start+120*(i+1)
        w=take(record_name,"frame index fast "+counters)
        if (w["frame"],w["index"],w["fast"])!=(end,i,int(3<=i<9)):
            raise ValueError("Broken schedule")
        n=w.get("calls",0)
        if unit in (2462,2463):
            if (w["pair"],w["render"],w["block"])!=(w["fast"],w["fast"],int(unit==2463)*w["fast"]):
                raise ValueError("Unexpected combined activation")
        elif unit in (2490,2491,2510):
            modules=7 if unit in (2491,2510) or w["fast"] else 3
            pair=2 if unit==2510 and w["fast"] else 1
            if (w["pair"],w["render"],w["main"],w["modules"])!=(pair,1,1,modules):
                raise ValueError("Missing render or logic path")
            if (bool(w["cs"])!=(unit==2491) or w["cs"]==host or
                (i and windows[0]["cs"]!=w["cs"])):
                raise ValueError("Unexpected command stream thread")
            if unit==2491 and details:
                if (not w["slices"] or w["concurrent"]>w["slices"] or w["overlapNs"]>w["csNs"]
                    or bool(w["concurrent"])!=bool(w["overlapNs"])):
                    raise ValueError("Inconsistent overlap samples")
                w["overlap_lower_ms_frame"]=w["overlapNs"]/120e6
                w["cs_during_logic_ms_frame"]=w["csNs"]/120e6
            elif any(w[k] for k in ("slices","concurrent","csNs","overlapNs")):
                raise ValueError("Unexpected clock sampling")
        elif unit==2480:
            if (w["pair"],w["render"],w["main"],w["modules"])!=(1,1,1,3*w["fast"]):
                raise ValueError("Missing or unexpected task-0 variant")
        elif unit==2470:
            if (w["pair"],w["render"],w["main"])!=(1,1,w["fast"]):
                raise ValueError("Main trial lost a required optimization")
        elif unit==323:
            if (w["ran"]!=w["fast"] or bool(n)!=bool(details) or w["eligible"]>n or
                (details and w["fast"] and not w["eligible"])):
                raise ValueError("Inactive main scan")
        elif unit==1330:
            if w["ran"]!=w["fast"] or bool(n)!=bool(details) or not w["eligible"]<=w["large"]<=n:
                raise ValueError("Missing or inactive local block experiment")
            if (details and w["fast"] and not w["eligible"] or w["prefix"]%16 or
                not w["eligible"]*240<=w["prefix"]<=w["eligible"]*65534*16):
                raise ValueError("Invalid local copy volume")
        elif unit==1426:
            if w["ran"]!=w["fast"] or bool(n)!=bool(details) or w["used"]!=n*w["fast"]:
                raise ValueError("Inactive or unexpected pair dispatch")
        elif unit==610:
            if w["ran"]!=w["fast"]:raise ValueError("Preparation not active in expected windows")
            if not details and any(w[k] for k in counters.split()[:-1]):
                raise ValueError("Counters in clean preparation trial")
            if details:
                excluded=n-w["eligible"]-w["alias"]
                if (not n or w["mapped"]>w["eligible"] or w["prefix"]%128 or not 272*n<=w["bytes"]<=65536*n or
                    not 128*w["eligible"]<=w["prefix"]<=w["bytes"]-144*w["eligible"] or
                    not max(w["foreignSrc"],w["foreignDst"])<=excluded<=w["foreignSrc"]+w["foreignDst"] or
                    (w["fast"] and not w["eligible"])):
                    raise ValueError("Invalid copy eligibility or volume")
        elif (bool(n)!=bool(details) or w["used"]!=n*w["fast"] or w["small"]>n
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
        if unit in (610,1426,1330,323,2470,2480,2490,2491,2510):w["render_cpu_ms_frame"]=next(r["cpu_ms_frame"] for r in costs["workers"] if r["presents"])
    if details:report["logic_worker"]=identity
    for name,group in (("first",windows[:3]),("trial",windows[3:9]),("last",windows[9:]),
                       ("reference",windows[:3]+windows[9:])):
        stats={key:round(mean(w[key] for w in group),5) for key in group[0] if key.endswith("_ms_frame")}
        if details:
            stats.update({key:sum(w[key] for w in group) for key in counters.split() if key!="cs"})
        if unit==2491:stats["cs_tid"]=group[0]["cs"]
        report[name]=stats
    report["savings_ms_frame"]={k:round(report["reference"][k]-report["trial"][k],5)
                                 for k in report["trial"] if k.endswith("_ms_frame")}
    return report


def by_frequency(report,events):
    """Sensitivity check using sampled policy 7 clocks, not thread placement."""
    samples={}
    for event in events:
        if (event["pid"],event["tid"])!=(report["pid"],report["host_tid"]):
            raise ValueError("Mixed frequency data")
        prefix,tail=event["data"].replace("\r","").split("\nTimes\n")
        live=re.findall(r"I OriNative: Live (\d+) ",prefix)
        if not live:continue
        frame=int(live[-1])
        if not report["start"]<frame<=report["start"]+report["frames"]:continue
        # Same policy order as the collector in poco_frames. Missing clocks
        # invalidate this poll rather than shifting the policy indices.
        rates=list(map(int,re.findall(r"(?m)^(\d+)$",tail.split("\nTask\n")[1])))
        samples.setdefault(frame,set()).add(rates[2] if len(rates)==3 else 0)
    groups={}
    omitted=[]
    key=("render_cpu_ms_frame" if report.get("unit") in (610,2490,2491) else "logic_cpu_ms_frame") if report["diagnostic"] else "host_cpu_ms_frame"
    for w in report["windows"]:
        clocks=[values for f,values in samples.items() if w["frame"]-120<f<=w["frame"]]
        rates=set().union(*clocks)
        if len(clocks)<2 or len(rates)!=1 or 0 in rates:
            omitted.append(w["index"])
            continue
        groups.setdefault(rates.pop(),[[],[]])[w["fast"]].append(w)
    result={}
    for khz,(ref,trial) in sorted(groups.items()):
        item=dict(reference_windows=[w["index"] for w in ref],trial_windows=[w["index"] for w in trial])
        for name,arm in (("reference",ref),("trial",trial)):
            if arm:item[name+"_ms"]=round(mean(w[key] for w in arm),5)
        if ref and trial:
            a,b=(mean(w[key] for w in arm) for arm in (ref,trial))
            if a<=0:raise ValueError("Invalid CPU reference")
            item.update(saved_ms=round(a-b,5),saved_pct=round((1-b/a)*100,3))
        result[str(khz)]=item
    return dict(metric=key,policy7_khz=result,mixed_or_missing=omitted)


def analyze_display(report,native,events):
    if report["diagnostic"]:raise ValueError("Worker timer active, rerun without cost for FPS")
    from poco_frames import interval_stats
    intervals=[]
    out=with_display(report,native,events,control_intervals=intervals)
    d=out["display"]
    controls=[d[k] for k in ("first","last")]
    out["reference_display"]=interval_stats(intervals)
    out["reference_fps"]=out["reference_display"]["fps"]
    out["trial_faster_than_both"]=all(d["trial"]["fps"]>w["fps"] for w in controls)
    return out


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix",type=Path)
    parser.add_argument("pid",type=int)
    parser.add_argument("--conditions",action="store_true",
                        help="Match sampled CPU frequencies from the same SurfaceFlinger capture")
    args=parser.parse_args()
    def read(suffix):return Path(str(args.prefix)+suffix).read_text(encoding="utf8")
    report=analyze(read("OriJobs.log"),read("OriTextures.log"),read("OriPerf.log"),args.pid)
    if args.conditions or not report["diagnostic"]:
        events=[json.loads(line) for line in read("sf.jsonl").splitlines()]
        if report["diagnostic"]:
            # Validate the scene and presentation without reporting profiled FPS.
            with_display(report,read("OriNative.log"),events)
        else:
            report=analyze_display(report,read("OriNative.log"),events)
        if args.conditions:report["frequency_check"]=by_frequency(report,events)
    print(json.dumps(report,indent=2))
