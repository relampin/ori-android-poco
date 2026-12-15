"""Build and time a standalone CPU-only decoder test on the connected POCO."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from statistics import median
import subprocess
import uuid

from build import CC,OUT,ROOT


def summarize(raw):
    samples=list(csv.DictReader(raw.splitlines()))
    result=[]
    if len(samples)!=36:raise ValueError("Expected 36 trials")
    for blocks in (256,512,1024):
        group=[r for r in samples if int(r["width_blocks"])==int(r["height_blocks"])==blocks]
        if [int(r["trial"]) for r in group]!=list(range(12)):raise ValueError("Missing or reordered trial")
        for lanes in (1,2,3):
            rows=[r for r in group if int(r["lanes"])==lanes]
            if len(rows)!=4:raise ValueError("Wrong thread count")
            times=[int(r["elapsed_ns"])/1e6 for r in rows]
            cpus=[int(r["cpu_ns"])/1e6 for r in rows]
            if min(times+cpus)<=0:raise ValueError("Invalid clock")
            if lanes==1:ref=median(times)
            result.append(dict(size=4*blocks,threads=lanes,median_ms=round(median(times),3),
                               cpu_ms=round(median(cpus),3),speedup=round(ref/median(times),3),
                               samples_ms=times))
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--device",action="store_true")
    a=p.parse_args()
    binary=OUT/"boot/test-bc7-rows"
    binary.parent.mkdir(parents=True,exist_ok=True)
    subprocess.run([*CC,"-fno-strict-aliasing","-fwrapv","-ffp-contract=off","-Werror=format",
                    ROOT/"tools/test_bc7_rows.c","-llog","-o",binary],check=True)
    if not a.device:return
    from phone_test import device
    phone,info=device()
    if info["model"]!="2311DRK48I":raise SystemExit("Unexpected model")
    if phone("shell","pidof com.poiopro.orinative || true"):
        raise SystemExit("Leave an active session untouched")
    def battery():
        return int(phone("shell","dumpsys battery | grep temperature:").split()[-1])/10
    before=battery()
    folder="/data/local/tmp/ori-bc7-"+uuid.uuid4().hex
    remote=folder+"/bench"
    phone("shell","mkdir",folder)
    try:
        phone("push",binary,remote)
        digest=hashlib.sha256(binary.read_bytes()).hexdigest()
        if phone("shell","sha256sum",remote).split()[0]!=digest:
            raise ValueError("Binary verification failed")
        phone("shell","chmod","700",remote)
        output=phone("shell",remote)
    finally:
        phone("shell","rm","-f",remote)
        phone("shell","rmdir",folder)
    report=dict(sha256=digest,model=info["model"],battery_c=[before,battery()],results=summarize(output))
    data=OUT/"managed/device-runs"
    data.mkdir(exist_ok=True,parents=True)
    path=data/("bc7-rows-"+folder[-12:])
    path.with_suffix(".csv").write_text(output+"\n",encoding="utf8")
    path.with_suffix(".json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(path)
    for row in report["results"]:
        print(row["size"],row["threads"],row["median_ms"],row["speedup"])


if __name__=="__main__":main()
