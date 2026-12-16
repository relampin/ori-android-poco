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
    stamps=set()
    bounds={}
    for row in rows:
        prefix,rest=row["data"].replace("\r","").split("\nTimes\n")
        for ts,k in re.findall(r"(\d+\.\d+)\s+\d+\s+\d+ I OriNative: Live (\d+) ",prefix):
            bounds[int(k)]=round(float(ts)*1e9)
        values=rest.split("\nTask\n")[0]
        stamps.update(int(t) for t in re.findall(r"(?m)^\d+\s+(\d+)\s+\d+$",values) if 0<int(t)<PENDING)
    start,end=(bounds[section[k]] for k in ("first","last"))
    times=sorted(t for t in stamps if start<=t<=end)
    pairs=list(zip(times,times[1:]))
    if [b-a for a,b in pairs]!=measured:raise ValueError("Mismatched intervals")
    return pairs


def decompose(pairs,states,offset):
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
    if not result:raise ValueError("Trace does not cover any whole display intervals")
    return sorted(result,key=lambda r:r["wall_ms"],reverse=True)


def slow_frames(text,pid,tid,first,last):
    """Attribute long executor samples within the trial, separate from display timing."""
    from poco_workers import rows
    samples=[]
    prev=0
    for thread,line in rows(text,pid,"OriPerf"):
        if not line.startswith("SlowFrame "):continue
        m=re.fullmatch(r"SlowFrame frame=(\d+) endNs=(\d+) wallUs=(\d+) cpuUs=(\d+) cpu=(-?\d+)"
                       r"(?: minor=(-?\d+) major=(-?\d+) voluntary=(-?\d+) forced=(-?\d+))?",line)
        if not m or thread!=tid:raise ValueError("Unrecognized slow-frame report")
        frame,end,wall,cpu,core=map(int,m.groups()[:5])
        if not first<frame<=last:continue
        if frame<=prev or wall<130000 or cpu>wall+1000 or not end:
            raise ValueError("Unexpected frame order or clock")
        prev=frame
        row=dict(frame=frame,end_ns=end,wall_us=wall,cpu_us=cpu,core=core)
        counters=m.groups()[5:]
        if counters[0] is not None:
            counts=list(map(int,counters))
            if min(counts)>=0:
                row.update(zip(("minor","major","voluntary","forced"),counts))
            elif counts!=[-1]*4:raise ValueError("Partial resource counters")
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
        executor=slow_frames(read("OriPerf.log"),pid,tid,start+360,start+1080)
    return dict(pid=pid,tid=tid,diagnostic=True,observed=len(result),available=len(pairs),
                executor_slow_frames=executor,
                above_200_ms=sum(x["wall_ms"]>200 for x in result),slowest=result[:12])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix")
    parser.add_argument("--processor",default=".local/ori-profile-tools/trace_processor_shell.exe")
    a=parser.parse_args()
    metrics=analyze(a.prefix,a.processor)
    Path(a.prefix+"scheduler-windows.json").write_text(json.dumps(metrics,indent=2),encoding="utf8")
    print(metrics["observed"],"of",metrics["available"],"matched;",metrics["above_200_ms"],"over 200 ms")
    print(metrics["slowest"][:3])
