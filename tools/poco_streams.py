"""Synthetic two-stream experiment using reference counts, not game addresses or contents."""
import argparse
import csv
import json
from pathlib import Path
from statistics import median
import subprocess
from build import CC,OUT,ROOT
from poco_native_jobs import execute


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("report",type=Path,help="Validated JSON from poco_dual.py")
    p.add_argument("--device",action="store_true")
    a=p.parse_args()
    report=json.loads(a.report.read_text(encoding="utf-8-sig"))
    if report["frames"]!=480 or [w["mode"] for w in report["windows"]]!=[1,2,2,1]:
        raise ValueError("Require a complete reference")
    params={}
    for slot,label in (("0","MAIN"),("11","RENDER")):
        r=report["reference"][slot]
        n=round(r["copies"]/240)
        size=round(r["bytes"]/240)
        if not 1<=n<=65536 or not n<=size<=16*1024*1024:raise ValueError("Unsupported stream size")
        params[label+"_COUNT"]=n
        params[label+"_BYTES"]=size
    binary=OUT/"boot/test-copy-batch"
    binary.parent.mkdir(parents=True,exist_ok=True)
    subprocess.run([*CC,*[f"-D{k}={v}" for k,v in params.items()],"-D_GNU_SOURCE","-Werror=format",
                    ROOT/"tools/test_copy_batch.c",ROOT/"android/managed/native_jobs.c","-o",binary],check=True)
    if not a.device:return
    raw,record,tag=execute(binary)
    rows=[{k:int(v) for k,v in row.items()} for row in csv.DictReader(raw.splitlines())]
    if len(rows)!=100:raise ValueError("Wrong trial count")
    results=[]
    for n in (0,1,2,4,8):
        values=[x for x in rows if x["limit"]==n]
        if [x["round"] for x in values]!=list(range(1,21)):
            raise ValueError("Incomplete rounds")
        if any(not 0<x["active"]<=x["available"]<=max(n,1) or x["elapsed_ns"]<=0 for x in values):
            raise ValueError("Invalid participant count or duration")
        results.append(dict(limit=n,wall_us=median(x["elapsed_ns"] for x in values)/1000,
                            cpu_us=median(x["cpu_ns"] for x in values)/1000,
                            active_max=max(x["active"] for x in values)))
    record.update(synthetic=True,pid_reference=report["pid"],params=params,results=results)
    dest=OUT/"managed/device-runs"/("streams-"+tag)
    dest.parent.mkdir(exist_ok=True,parents=True)
    dest.with_suffix(".csv").write_text(raw+"\n",encoding="utf8")
    dest.with_suffix(".json").write_text(json.dumps(record,indent=2),encoding="utf8")
    print(dest)
    print(params)
    print(results)


if __name__=="__main__":main()
