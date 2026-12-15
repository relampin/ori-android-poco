"""Compare fixed opening frames before, during and after the opt-in swap test."""
import argparse
import json
from pathlib import Path
import re
from statistics import mean

from poco_frames import parse

# First 120 presentations after each switch are outside both measurements.
REGIONS = (("A1",240,600),("B",720,1320),("A2",1440,1800))


def phases(graphics):
    if "PresentProbe " in graphics or "ActorMesh frame=" in graphics:
        raise ValueError("Disable diagnostic probes in the timed run")
    switches=re.findall(r"SwapTrial frame=(\d+) reuse=(\d+)",graphics)
    if switches!=[("1","0"),("601","1"),("1321","0")]:
        raise ValueError("Missing or repeated switch")
    batches={}
    for line in graphics.splitlines():
        if "PresentTiming " not in line:
            continue
        row={k:int(v) for k,v in re.findall(r"(\w+)=(\d+)",line)}
        if not any(lo<row["frame"]<=hi for _,lo,hi in REGIONS):
            continue
        if row["frame"] in batches or row["samples"]!=120 or row["inspect"]:
            raise ValueError("Duplicate or invalid batch")
        batches[row["frame"]]=row
    result={}
    for label,start,end in REGIONS:
        subset=[batches.get(f) for f in range(start+120,end+1,120)]
        if not all(subset):
            raise ValueError("Incomplete timing coverage")
        means={key:mean(row[key+"Us"] for row in subset)/1000
               for key in ("present","presentCpu","outside","outsideCpu")}
        means["frames"]=end-start
        means["thread_ms"]=round(means["outsideCpu"]+means["presentCpu"],4)
        means["internal_fps"]=round(1000/(means["outside"]+means["present"]),3)
        result[label]=means
    return result


def analyze(base,pid):
    def read(suffix):
        return Path(str(base)+suffix).read_text(encoding="utf8")
    if Path(str(base)+"OriPerf.log").exists() and "enabled=1" in read("OriPerf.log"):
        raise ValueError("Disable CPU sampling")
    graphics=read("OriTextures.log")
    native=read("OriNative.log")
    if not all(re.search(rf"\s{pid}\s+\d+ I Ori{tag}:",text)
               for text,tag in ((native,"Native"),(graphics,"Textures"))):
        raise ValueError("Mixed process")
    result=phases(graphics)
    rows=[json.loads(s) for s in read("sf.jsonl").splitlines()]
    live=[int(f) for f in re.findall(r"OriNative: Live (\d+) \d+ \d+ 307 \d+ 0 ",native)]
    for label,start,end in REGIONS:
        frames=[f for f in live if start<=f<=end]
        if len(frames)<2 or frames[-1]-frames[0]<160:
            raise ValueError("Insufficient coverage of opening")
        result[label]["display"]=parse(rows,pid,frames[0],frames[-1])
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("prefix",type=Path)
    p.add_argument("pid",type=int)
    a=p.parse_args()
    result=analyze(a.prefix,a.pid)
    Path(str(a.prefix)+"swap.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    for name,r in result.items():
        d=r["display"]
        print(name,d["first"],d["last"],d["fps"],d["p95_ms"],r["thread_ms"],r["present"],d["battery_deci_c"])
