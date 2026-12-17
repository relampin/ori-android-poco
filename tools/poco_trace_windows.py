"""Match foreground presentation intervals to scheduler states from a separate diagnostic."""
import argparse
import csv
from io import StringIO
import json
from pathlib import Path
import re
import subprocess

from poco_frames import parse,PENDING


def intervals(rows,pid,section):
    # Use exactly the same validated SurfaceFlinger bounds as the FPS report.
    measured=[]
    stats=parse(rows,pid,section["first"],section["last"],intervals_ns=measured)
    if stats!=section:raise ValueError("Inconsistent display evidence")
    return display_pairs(rows,section["first"],section["last"],measured)


def display_pairs(rows,first,last,measured):
    """Match exact prevalidated deltas from either a fixed or a moving scene."""
    stamps=set()
    bounds={}
    for row in rows:
        prefix,rest=row["data"].replace("\r","").split("\nTimes\n")
        for ts,k in re.findall(r"(\d+\.\d+)\s+\d+\s+\d+ I OriNative: Live (\d+) ",prefix):
            bounds[int(k)]=round(float(ts)*1e9)
        values=rest.split("\nTask\n")[0]
        stamps.update(int(t) for t in re.findall(r"(?m)^\d+\s+(\d+)\s+\d+$",values) if 0<int(t)<PENDING)
    start,end=bounds[first],bounds[last]
    times=sorted(t for t in stamps if start<=t<=end)
    pairs=list(zip(times,times[1:]))
    if [b-a for a,b in pairs]!=measured:raise ValueError("Mismatched intervals")
    return pairs


def decompose(pairs,states,offset,*,require_match=True):
    """Only keep fully observed intervals and never infer GPU time from thread state."""
    result=[]
    i=0
    for a,b in pairs:
        a+=offset
        b+=offset
        while i<len(states) and states[i][1]<=a:i+=1
        j=i
        counts={}
        edge=a
        while j<len(states) and states[j][0]<b:
            begin,end,state=states[j]
            lo,hi=max(begin,a),min(end,b)
            if lo!=edge:break
            counts[state]=counts.get(state,0)+hi-lo
            edge=hi
            j+=1
        if edge!=b:continue
        result.append(dict(end_ns=b-offset,wall_ms=round((b-a)/1e6,3),
                           states_ms={k:round(v/1e6,3) for k,v in counts.items()}))
    if require_match and not result:raise ValueError("Trace does not cover any whole display intervals")
    return sorted(result,key=lambda r:r["wall_ms"],reverse=True)


def match_executor(samples,states,offset):
    """Join MONOTONIC executor intervals to scheduling, independently of display."""
    matched=[]
    previous=0
    for item in samples:
        end=item["end_ns"]
        start=end-item["wall_us"]*1000
        if start<previous or start>=end:raise ValueError("Invalid executor timeline")
        previous=end
        matched.append((start,end))
    extra={r["end_ns"]:r["states_ms"] for r in decompose(matched,states,offset,require_match=False)}
    result=[]
    for item in samples:
        row=dict(item)
        times=extra.get(item["end_ns"])
        if times is not None:
            row["states_ms"]=times
            row["thread_clock_delta_ms"]=round(item["cpu_us"]/1000-times.get("Running",0),3)
        result.append(row)
    return result


def display_gaps(rows,pairs):
    """FrameTracker.dumpStats columns: desired, actual present, fence ready.
    Compare consecutive readiness stamps. This is not a GPU duration.
    """
    slow=[(a,b) for a,b in pairs if b-a>200_000_000]
    wanted={t for pair in slow for t in pair}
    if not wanted:return []
    ready={}
    for row in rows:
        payload=row["data"].replace("\r","").split("\nTimes\n")[1].split("\nTask\n")[0]
        for pres,stamp in re.findall(r"(?m)^\d+\s+(\d+)\s+(\d+)$",payload):
            t,r=int(pres),int(stamp)
            if t not in wanted or not 0<r<PENDING:continue
            if ready.setdefault(t,r)!=r:raise ValueError("Conflicting frame-ready stamps")
    result=[]
    for a,b in slow:
        entry=dict(end_ns=b,display_ms=round((b-a)/1e6,3),ready_interval_ms=None,
                   ready_to_display_ms=None,previous_ready_to_display_ms=None)
        if a in ready and b in ready and ready[a]<=a and ready[b]<=b and ready[a]<ready[b]:
            entry.update(ready_interval_ms=round((ready[b]-ready[a])/1e6,3),
                         ready_to_display_ms=round((b-ready[b])/1e6,3),
                         previous_ready_to_display_ms=round((a-ready[a])/1e6,3))
        result.append(entry)
    return result


def display_only(prefix):
    """Recheck pre-existing clean reports, without a Perfetto recording."""
    r=json.loads(Path(prefix+"conditions.json").read_text(encoding="utf8"))
    if r["diagnostic"]:raise ValueError("Use the diagnostic analyzer with a trace")
    rows=[json.loads(line) for line in Path(prefix+"sf.jsonl").read_text(encoding="utf8").splitlines()]
    groups={}
    for name in ("first","trial","last"):
        pairs=intervals(rows,r["pid"],r["display"][name])
        gaps=display_gaps(rows,pairs)
        groups[name]=dict(intervals=len(pairs),above_200_ms=len(gaps),gaps=gaps)
    return dict(pid=r["pid"],diagnostic=False,groups=groups)


def slow_frames(text,pid,tid,first,last):
    """Attribute long executor samples within the trial, separate from display timing."""
    from poco_workers import rows
    samples=[]
    prev=0
    for thread,line in rows(text,pid,"OriPerf"):
        if not line.startswith("SlowFrame "):continue
        m=re.fullmatch(r"SlowFrame frame=(\d+) endNs=(\d+) wallUs=(\d+) cpuUs=(\d+) cpu=(-?\d+)"
                       r"(?: minor=(-?\d+) major=(-?\d+) voluntary=(-?\d+) forced=(-?\d+))?"
                       r"(?: logicUs=(-?\d+) renderUs=(-?\d+) otherUs=(-?\d+))?",line)
        if not m or thread!=tid:raise ValueError("Unrecognized slow-frame report")
        frame,end,wall,cpu,core=map(int,m.groups()[:5])
        if not first<frame<=last:continue
        if frame<=prev or wall<130000 or cpu>wall+1000 or not end:
            raise ValueError("Unexpected frame order or clock")
        prev=frame
        row=dict(frame=frame,end_ns=end,wall_us=wall,cpu_us=cpu,core=core)
        counters=m.groups()[5:9]
        if counters[0] is not None:
            counts=list(map(int,counters))
            if min(counts)>=0:
                row.update(zip(("minor","major","voluntary","forced"),counts))
            elif counts!=[-1]*4:raise ValueError("Partial resource counters")
        parts=m.groups()[9:12]
        if parts[0] is not None:
            us=list(map(int,parts))
            if min(us)>=0:
                # Truncating the two clock endpoints can add up to one microsecond.
                if sum(us)>cpu+1:raise ValueError("Worker CPU exceeds executor time")
                row.update(zip(("logic_us","render_us","other_us"),us))
                row["unattributed_us"]=max(0,cpu-sum(us))
            elif us!=[-1]*3:raise ValueError("Partial worker split")
        samples.append(row)
    return samples


def analyze(prefix,processor):
    def read(key):return Path(prefix+key).read_text(encoding="utf8")
    r=json.loads(read("conditions.json"))
    rows=[json.loads(line) for line in read("sf.jsonl").splitlines()]
    pid,tid=int(r["pid"]),int(r["host_tid"])
    if "display" in r:section=r["display"]["trial"]
    else:
        from poco_dual import with_display
        section=with_display(r,read("OriNative.log"),rows)["display"]["trial"]
    def query(sql):
        cmd=[processor,"-Q",sql,prefix+"sched.perfetto"]
        data=subprocess.check_output(cmd,encoding="utf8",stderr=subprocess.PIPE)
        return list(csv.DictReader(StringIO(data)))
    if query("SELECT name FROM stats WHERE severity='data_loss' AND value>0"):
        raise ValueError("Trace has data loss")
    offsets=[int(t["diff"]) for t in query("SELECT ts-clock_value AS diff FROM clock_snapshot WHERE clock_name='MONOTONIC'")]
    if not offsets or max(offsets)-min(offsets)>1000000:raise ValueError("Unstable time base")
    offset=sum(offsets)//len(offsets)
    states=[(int(s["ts"]),int(s["finish"]),s["state"]) for s in query(f"""
        SELECT s.ts,s.ts+s.dur AS finish,s.state FROM thread_state s JOIN thread t USING(utid)
        JOIN process p USING(upid) WHERE p.pid={pid} AND t.tid={tid} AND s.dur>0
        AND p.name='com.poiopro.orinative' ORDER BY s.ts""")]
    pairs=intervals(rows,pid,section)
    result=decompose(pairs,states,offset)
    executor=None
    if r["diagnostic"]:
        start=r["start"]
        raw=slow_frames(read("OriPerf.log"),pid,tid,start+360,start+1080)
        executor=match_executor(raw,states,offset)
    return dict(pid=pid,tid=tid,diagnostic=True,observed=len(result),available=len(pairs),
                executor_slow_frames=executor,display_gaps=display_gaps(rows,pairs),
                above_200_ms=sum(x["wall_ms"]>200 for x in result),slowest=result[:12])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix")
    parser.add_argument("--processor",default=".local/ori-profile-tools/trace_processor_shell.exe")
    parser.add_argument("--display-only",action="store_true",help="Inspect ready-to-display lags in a clean FPS report")
    a=parser.parse_args()
    if a.display_only:
        metrics=display_only(a.prefix)
        Path(a.prefix+"display-gaps.json").write_text(json.dumps(metrics,indent=2),encoding="utf8")
        print({k:v["above_200_ms"] for k,v in metrics["groups"].items()})
        raise SystemExit(0)
    metrics=analyze(a.prefix,a.processor)
    Path(a.prefix+"scheduler-windows.json").write_text(json.dumps(metrics,indent=2),encoding="utf8")
    print(metrics["observed"],"of",metrics["available"],"matched;",metrics["above_200_ms"],"over 200 ms")
    print(metrics["slowest"][:3])
