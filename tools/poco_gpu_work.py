"""Measure this game's GPU work duration via Android's non-root GPU service.
Android accounts active time per UID. A driver can report periods late, so use
long in-scene windows. This does not measure global utilization or shader load.
"""
import argparse
import csv
from decimal import Decimal
from pathlib import Path
import re
import subprocess
import time

ROOT=Path(__file__).resolve().parents[1]
PACKAGE="com.poiopro.orinative"
OUT=ROOT/"build/managed/device-runs"

def reading(raw,pid,uid):
    lines=raw.strip().splitlines()
    if not lines or lines[0].strip()!=str(pid):return None
    times=[int(Decimal(t)*1000) for t in re.findall(r"^(\d+\.\d+)\s+\d+\.\d+\s*$",raw,re.M)]
    matches=re.findall(rf"^(?:\[errors:(\d+)\])?0 {uid} (\d+) (\d+)\s*$",raw,re.M)
    if len(matches)!=1 or len(times)!=2 or not 0<=times[1]-times[0]<=500:return None
    errors,active,inactive=matches[0]
    live=re.findall(r"(\d+:\d+:\d+\.\d+)\s+\d+\s+\d+ I OriNative: Live (\d+) \d+ \d+ (\d+)",raw)
    clock,f,scene=live[-1] if live else ("",-1,-1)
    return dict(uptime_ms=sum(times)//2,read_ms=times[1]-times[0],pid=pid,uid=uid,
                active_ns=int(active),inactive_ns=int(inactive),errors=int(errors or 0),
                last_live=clock,frame=int(f),level=int(scene))

def summary(rows):
    if len(rows)<2:raise ValueError("Need two or more samples")
    for a,b in zip(rows,rows[1:]):
        if any(int(a[k])!=int(b[k]) for k in ("uid","pid","errors")):
            raise ValueError("Process changed or driver reported errors")
        if int(b["active_ns"])<int(a["active_ns"]) or int(b["uptime_ms"])<=int(a["uptime_ms"]):
            raise ValueError("Counter reset or invalid time")
    a,b=rows[0],rows[-1]
    seconds=(int(b["uptime_ms"])-int(a["uptime_ms"]))/1000
    active=(int(b["active_ns"])-int(a["active_ns"]))/1e9
    if seconds<20 or active>seconds:raise ValueError("Short or inconsistent GPU accounting window")
    return dict(seconds=seconds,active_seconds=round(active,3),gpu_active_percent=round(100*active/seconds,2))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--serial",required=True)
    p.add_argument("--pid",type=int,required=True)
    p.add_argument("--seconds",type=int,default=600)
    args=p.parse_args()
    adb=[ROOT/".local/platform-tools/adb.exe","-s",args.serial,"shell"]
    def read(s):
        return subprocess.check_output([*adb,s],encoding="utf8",timeout=12)
    info=read(f"cmd package list packages -U {PACKAGE}")
    uid=int(re.search(rf"^package:{re.escape(PACKAGE)} uid:(\d+)$",info,re.M)[1])
    output=OUT/f"gpu-work-{args.pid}-{int(time.time())}.csv"
    print(output,flush=True)
    command=(f"pidof {PACKAGE};cat /proc/uptime;dumpsys gpu --gpuwork | grep ' {uid} ';"
             f"cat /proc/uptime;logcat --pid={args.pid} -d -s OriNative:I |grep 'Live '|tail -1")
    end=time.monotonic()+args.seconds
    writer=None
    OUT.mkdir(parents=True,exist_ok=True)
    with output.open("x",newline="",encoding="utf8") as fd:
        while time.monotonic()<end:
            raw=read(command)
            if raw.split("\n")[0].strip()!=str(args.pid):break
            row=reading(raw,args.pid,uid)
            if row:
                if not writer:
                    writer=csv.DictWriter(fd,fieldnames=list(row))
                    writer.writeheader()
                writer.writerow(row)
                fd.flush()
            time.sleep(4)
if __name__=="__main__":main()
