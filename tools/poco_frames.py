"""Collect and validate SurfaceView presentation timestamps on an unmodified Android build."""
import argparse
import json
import math
from pathlib import Path
import re
import shlex
from statistics import mean,median
import subprocess
import time

PACKAGE="com.poiopro.orinative"
ADB=Path(__file__).resolve().parents[1]/".local/platform-tools/adb.exe"
PENDING=(1<<63)-1


def collect(serial,pid,tid,output,seconds,interval=3.6,*,stop=None):
    if not 0.5<=interval<=10:raise ValueError("Choose a poll interval of 0.5 to 10 s")
    def shell(cmd):
        return subprocess.check_output([ADB,"-s",serial,"shell",cmd],encoding="utf8",errors="replace",timeout=15)
    layers=shell("dumpsys SurfaceFlinger --list")
    matches=re.findall(r"\{([a-f0-9]+ SurfaceView\["+re.escape(PACKAGE)+r"/[^]]+\]\(BLAST\)#\d+)",layers)
    if len(matches)!=1:raise RuntimeError("Expected one app SurfaceView")
    print(matches[0],flush=True)
    query=f"""pidof {PACKAGE}
logcat --pid={pid} -v monotonic -d -s OriNative:I 2>/dev/null | grep -E 'Live |Surface 0 ' | tail -10
echo Times
dumpsys SurfaceFlinger --latency {shlex.quote(matches[0])}
echo Task
read clock_start unused </proc/uptime
cat /proc/{pid}/task/{tid}/schedstat
read clock_end unused </proc/uptime
echo Clock "$clock_start" "$clock_end"
cat /proc/{pid}/status | grep -E 'VmRSS|VmHWM'
cat /sys/devices/system/cpu/cpufreq/policy*/scaling_cur_freq
dumpsys battery | grep -E '^  (temperature|voltage|Charge counter):'
dumpsys thermalservice | grep 'Thermal Status:'|head -1"""
    deadline=time.monotonic()+seconds
    with output.open("x",encoding="utf8") as f:
        while time.monotonic()<deadline:
            raw=shell(query)
            if raw.splitlines()[0].strip()!=str(pid):break
            if not re.search(r"(?m)^Times\r?$",raw):raise ValueError("No SurfaceFlinger data")
            f.write(json.dumps(dict(pid=pid,tid=tid,layer=matches[0],data=raw))+"\n")
            f.flush()
            if stop is None:time.sleep(interval)
            elif stop.wait(interval):break


def percentile(values,q):
    pos=q*(len(values)-1)
    lo=int(pos)
    return values[lo]+(values[min(lo+1,len(values)-1)]-values[lo])*(pos-lo)


def distribution(times):
    return interval_stats([b-a for a,b in zip(times,times[1:])])


def interval_stats(deltas_ns):
    """Combine measured intervals without bridging gaps between separate runs."""
    if not deltas_ns or min(deltas_ns)<=0:
        raise ValueError("Insufficient or unordered timestamps")
    ms=sorted(delta/1e6 for delta in deltas_ns)
    stats=dict(intervals=len(ms),seconds=round(sum(ms)/1000,4),fps=round(1000/mean(ms),3),
               mean_ms=round(mean(ms),3),max_ms=round(ms[-1],3),
               above_60fps_budget_percent=round(100*sum(x>1000/60 for x in ms)/len(ms),2),
               above_33ms_percent=round(100*sum(x>1000/30 for x in ms)/len(ms),2))
    for q in (50,90,95,99):
        stats[f"p{q}_ms"]=round(percentile(ms,q/100),3)
    # Mean time of the slowest fraction, converted back to FPS. Require five intervals.
    for div,label in ((100,"low_1"),(1000,"low_0_1")):
        stats[label]=round(1000/mean(ms[-math.ceil(len(ms)/div):]),3) if len(ms)>=5*div else None
    return stats


def parse(rows,pid,first,last,*,allow_input=False,intervals_ns=None):
    identity=None
    previous=set()
    gaps=[]
    seen=set()
    live={}
    surface={}
    metrics={}
    for row in rows:
        key=(row["pid"],row["tid"],row["layer"])
        if key[0]!=pid or (identity and key!=identity):raise ValueError("Mixed targets")
        identity=key
        prefix,rest=row["data"].replace("\r","").split("\nTimes\n")
        payload,task=rest.split("\nTask\n")
        current={int(t) for t in re.findall(r"(?m)^\d+\s+(\d+)\s+\d+$",payload) if 0<int(t)<PENDING}
        if not current:continue
        if previous and not previous.intersection(current):gaps.append((max(previous),min(current)))
        previous=current
        seen.update(current)
        for color,frame in re.findall(r"Surface 0 nonblack=(\d+) frame=(\d+)",prefix):
            surface[int(frame)]=int(color)
        ticks=re.findall(r"(\d+\.\d+)\s+\d+\s+\d+ I OriNative: Live (\d+) \d+ \d+ (\d+) \d+ (\d+)",prefix)
        for stamp,frame,level,keys in ticks:
            live[int(frame)]=(round(float(stamp)*1e9),int(level),int(keys))
        if ticks:
            metrics[int(ticks[-1][1])]=task
    if first not in live or last not in live or last<=first:raise ValueError("Missing Live bounds")
    points=[live[f] for f in sorted(live) if first<=f<=last]
    if len({l for t,l,k in points})!=1:raise ValueError("Scene changed")
    keys=[k for t,l,k in points]
    if any(a>b for a,b in zip(keys,keys[1:])):raise ValueError("Input counter reset")
    if not allow_input and keys[0]!=keys[-1]:raise ValueError("Inputs changed")
    if any(not n for f,n in surface.items() if first<=f<=last):raise ValueError("Black frame sampled")
    start,end=live[first][0],live[last][0]
    if any(b>start and a<end for a,b in gaps):raise ValueError("Surface buffer did not overlap")
    stamps=sorted(t for t in seen if start<=t<=end)
    if abs(len(stamps)-(last-first))>max(3,(last-first)*0.02):
        raise ValueError(f"Live and displayed frames disagree {last-first} vs {len(stamps)}")
    deltas=[b-a for a,b in zip(stamps,stamps[1:])]
    result=interval_stats(deltas)
    if intervals_ns is not None:intervals_ns.extend(deltas)
    result.update(pid=pid,tid=identity[1],scene=live[first][1],keys=live[first][2],
                  first=first,last=last,live_delta=last-first)
    if allow_input:
        result.update(keys_end=keys[-1],input_delta=keys[-1]-keys[0],allow_input=True)
    logs=[(f,metrics[f]) for f in sorted(metrics) if first<=f<=last]
    for item,pattern in (("rss_kib",r"VmRSS:\s*(\d+)"),("battery_deci_c",r"temperature:\s*(\d+)"),
                         ("thermal_status",r"Thermal Status:\s*(\d+)"),("charge_counter",r"Charge counter:\s*(\d+)")):
        data=[int(v) for _,text in logs for v in re.findall(pattern,text)]
        if data:result[item]=dict(min=min(data),median=median(data),max=max(data))
    freq=[list(map(int,re.findall(r"(?m)^(\d+)$",text))) for _,text in logs]
    if freq and all(len(x)==3 for x in freq):
        result["cpu_khz"]={p:dict(min=min(x),median=median(x),max=max(x))
                            for p,x in zip(("0","4","7"),zip(*freq))}
    sched=[(f,*map(int,m.groups())) for f,text in logs if (m:=re.match(r"(\d+) (\d+) (\d+)",text))]
    if len(sched)>1:
        a,b=sched[0],sched[-1]
        # Live is a periodic game log. It can be several seconds old by the
        # time schedstat is read. Bracket the latter on the device itself.
        cpu=(b[1]-a[1])/1e6
        queue=(b[2]-a[2])/1e6
        endpoints=[metrics[item[0]] for item in (a,b)]
        if any("Clock " in text for text in endpoints):
            clocks=[re.search(r"(?m)^Clock (\d+\.\d+) (\d+\.\d+)$",text) for text in endpoints]
            if not all(clocks):return result
            (a0,a1),(b0,b1)=[tuple(float(v)*1000 for v in m.groups()) for m in clocks]
            if not a0<=a1<b0<=b1:return result
            elapsed=(b0+b1-a0-a1)/2
            # /proc/uptime reports hundredths of a second.
            error=((a1-a0)+(b1-b0))/2+10
        else:
            # Historical captures only have the coarse Live time.
            elapsed=(live[b[0]][0]-live[a[0]][0])/1e6
            error=0
        if min(cpu,queue)<0 or elapsed<=0 or cpu>elapsed+error:return result
        result["task_samples"]=len(sched)
        result["task_elapsed_ms"]=round(elapsed,3)
        if error:result["task_elapsed_error_ms"]=round(error,3)
        result["task_cpu_ms"]=round(cpu,3)
        result["task_runqueue_ms"]=round(queue,3)
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file",type=Path)
    p.add_argument("pid",type=int)
    p.add_argument("--serial")
    p.add_argument("--tid",type=int)
    p.add_argument("--seconds",type=int,default=1200)
    p.add_argument("--interval",type=float,default=3.6,help="Seconds between SurfaceFlinger polls")
    p.add_argument("--window",type=int,nargs=2)
    p.add_argument("--allow-input",action="store_true",help="Report interactive play in a single scene")
    a=p.parse_args()
    if a.allow_input and not a.window:p.error("--allow-input requires --window")
    if a.window:
        report=parse([json.loads(line) for line in a.file.read_text().splitlines()],a.pid,*a.window,allow_input=a.allow_input)
        print(json.dumps(report,indent=2))
    else:
        if not a.serial or not a.tid:p.error("Supply device serial and Unity TID for capture")
        collect(a.serial,a.pid,a.tid,a.file,a.seconds,a.interval)
