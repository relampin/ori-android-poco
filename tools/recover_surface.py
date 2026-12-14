"""Merge logcat after a USB interruption, without restarting Unity or touching the save."""
from datetime import datetime
from pathlib import Path
import json,re,sys
from poco_progress import PROBE_TAGS,save_probe_logs

def timestamp(row):
    try:return datetime.strptime("2000-"+row[:18],"%Y-%m-%d %H:%M:%S.%f")
    except ValueError:return None

def merge(dest,version,pid,raw):
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:-(?:fade|blur))?",version) or not re.fullmatch(r"[1-9]\d{0,7}",pid):
        raise ValueError("Invalid run")
    name=f"surface-{version}-{pid}"
    def path(tag):return dest/f"{name}-{tag}.log"
    def read(tag):
        p=path(tag)
        return p.read_text(encoding="utf8") if p.is_file() else ""
    stamps=[timestamp(row) for tag in PROBE_TAGS for row in read(tag).splitlines()[:1]]
    start=min((stamp for stamp in stamps if stamp),default=None)
    if not start:raise ValueError("No previous capture for this PID")
    valid=[]
    for line in raw.splitlines():
        stamp=timestamp(line)
        if not stamp:continue
        if start.month==12 and stamp.month==1:stamp=stamp.replace(year=2001)
        if 0 <= (stamp-start).total_seconds() <= 930:valid.append(line)
    save_probe_logs(dest,version,pid,"\n".join(valid))
    stream=read("OriSurface")
    entries=re.findall(r"\bProgress (\d+) (\d+) (\d+) (\d+) (\d+)",stream)
    end=re.search(r"\bBounded (\d+) (\d+)\s*$",stream,re.M)
    samples=re.search(r"\bSamples (\d+) (\d+) (\d+)\s*$",stream,re.M)
    fr,sh,images,lit,varied=map(int,entries[-1]) if entries else (None,)*5
    confirmed=bool(end and samples and int(end[1])>=6050 and (fr,sh)==tuple(map(int,end.groups()))
                   and 0<=int(samples[3])<=int(samples[2])<=int(samples[1]) and int(samples[1])>0)
    if confirmed:images,lit,varied=map(int,samples.groups())
    return dict(pid=pid,run=version,last_frame=fr,shaders=sh,images=images,lit=lit,varied=varied,
                confirmed_end=confirmed,stage_lines=len(re.findall(r"\bOriTextures\s*:\s+StageAfter target=",read("OriTextures"))),
                stop=re.findall(r"guest stop code=\d+ reason=(.*?) at=",read("OriUnwind")),gameplay_verified=False)

def main():
    from phone_test import device
    from build import OUT
    if len(sys.argv)!=3:raise SystemExit("Usage: recover_surface.py VERSION[-fade|-blur] PID")
    version,pid=sys.argv[1:]
    dest=OUT/"managed/device-runs"
    merge(dest,version,pid,"")
    phone,info=device()
    if info["model"]!="2311DRK48I":raise SystemExit("Unexpected device")
    raw=phone("logcat","--pid",pid,"-d","-v","threadtime","-s",*(tag+":I" for tag in PROBE_TAGS))
    result=merge(dest,version,pid,raw)
    (dest/f"surface-{version}-{pid}-recovery.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    print(json.dumps(result))
if __name__=="__main__":main()
