"""Measure DXVK work over completed presentation probe batches."""
import argparse
import json
from pathlib import Path
import re


def analyze(text,pid):
    rows=[]
    previous=None
    for line in text.splitlines():
        if not re.search(rf"\s{pid}\s+\d+\s+I OriTextures:\s+PresentProbe ",line):
            continue
        raw=line.split("PresentProbe ",1)[1]
        row={key:int(value) for key,value in re.findall(r"(\w+)=(\d+)(?=\s|$)",raw)}
        dim=re.search(r"size=(\d+x\d+)",raw)
        if not dim or row["calls"]!=120:
            raise ValueError("Incomplete probe batch")
        row["extent"]=dim[1]
        if previous and row["id"]-previous["id"]==row["calls"] and row["extent"]==previous["extent"]:
            counts={name:row[name+"Total"]-previous[name+"Total"]
                    for name in ("queue","presents","draws","passes")}
            if min(counts.values())<0 or counts["presents"]==0:
                raise ValueError("Reset or stalled DXVK counters")
            values={key:row[key] for key in ("id","extent","calls","recreate","suboptimal",
                                             "outdated","other","acquireRetry","acquireSuboptimal")}
            values.update({key+"_ms":round(row[key+"Us"]/1000/row["calls"],4)
                           for key in ("flush","sync","acquire","latency","recreate")})
            values["per_present"]={key:round(val/counts["presents"],3)
                                   for key,val in counts.items() if key!="presents"}
            values["total_present_delta"]=counts["presents"]
            rows.append(values)
        previous=row
    if not rows:
        raise ValueError("Need two consecutive batches from the same surface")
    return rows


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log",type=Path)
    parser.add_argument("pid",type=int)
    args=parser.parse_args()
    result=analyze(args.log.read_text(encoding="utf8"),args.pid)
    print(json.dumps(result,indent=2))
