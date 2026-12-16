"""Compare coarse parallel preparation of private buffers using measured totals."""
import argparse
import csv
import json
from pathlib import Path
from statistics import median
import subprocess

from build import CC,OUT,ROOT
from poco_native_jobs import execute


def dimensions(data):
    if data["unit"]!=610 or not data["diagnostic"] or data["frames"]!=1440:
        raise ValueError("Expected a complete instrumented preparation report")
    test=data["trial"]
    copies=round(test["eligible"]/720)
    blocks=round(test["prefix"]/(720*128))
    if (test["ran"]!=6 or test["prefix"]%128 or
        not 1<=copies<=65536 or not copies<=blocks<=131072):
        raise ValueError("No valid preparation volume")
    return copies,blocks


def summarize(raw):
    rows=[{k:int(v) for k,v in x.items()} for x in csv.DictReader(raw.splitlines())]
    if len(rows)!=192:raise ValueError("Incomplete experiment")
    result=[]
    for packed in (0,1):
        for limit in (1,2,4,8):
            r=[x for x in rows if x["packed"]==packed and x["limit"]==limit]
            if [x["round"] for x in r]!=list(range(1,25)):
                raise ValueError("Missing or duplicated result")
            if any(not 0<=x["mask"]<=0xffffffff or x["mask"].bit_count()>x["active"] for x in r):
                raise ValueError("Invalid sampled CPU mask")
            if any(not 1<=x["active"]<=x["lanes"]<=limit or min(x["wall"],x["cpu"])<=0 for x in r):
                raise ValueError("Invalid duration or activity")
            mask=0
            for x in r:mask|=x["mask"]
            result.append(dict(packed=packed,limit=limit,max_active=max(x["active"] for x in r),
                sampled_cpus=[i for i in range(32) if mask&(1<<i)],
                max_distinct_cpus=max(x["mask"].bit_count() for x in r),
                median_active=median(x["active"] for x in r),
                wall_us=round(median(x["wall"] for x in r)/1000,3),
                cpu_us=round(median(x["cpu"] for x in r)/1000,3)))
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("report",type=Path)
    p.add_argument("--device",action="store_true")
    a=p.parse_args()
    report=json.loads(a.report.read_text(encoding="utf8"))
    copies,blocks=dimensions(report)
    binary=OUT/"boot/test-prep-batch"
    subprocess.run([*CC,f"-DCOPIES={copies}",f"-DBLOCKS={blocks}","-D_GNU_SOURCE","-Werror=format",
                    ROOT/"tools/test_prep_batch.c",ROOT/"android/managed/native_jobs.c",
                    "-o",binary],check=True)
    if not a.device:return
    raw,meta,tag=execute(binary)
    results=summarize(raw)
    meta.update(synthetic=True,pid_reference=report["pid"],prefixes=copies,bytes=blocks*128,results=results)
    dest=OUT/"managed/device-runs"/("prep-batch-"+tag)
    dest.with_suffix(".csv").write_text(raw+"\n",encoding="utf8")
    dest.with_suffix(".json").write_text(json.dumps(meta,indent=2),encoding="utf8")
    print(dest)
    for r in results:print(r)


if __name__=="__main__":main()
