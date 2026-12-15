"""Build and time a standalone native scheduler test on the connected POCO."""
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
    rows=list(csv.DictReader(raw.splitlines()))
    results=[]
    for name,sizes,trials in (("copy330",[16*((1024<<i)-1) for i in range(7)],12),
                              ("bc7",[4*x*x for x in (1024,2048,4096)],4)):
        for size in sizes:
            for limit in (1,2,4,8):
                cur=[r for r in rows if r["kernel"]==name and int(r["bytes"])==size
                     and int(r["limit"])==limit]
                if [int(r["trial"]) for r in cur]!=list(range(trials)):
                    raise ValueError("Incomplete or repeated trials")
                times=[int(r["elapsed_ns"])/1e6 for r in cur]
                if min(times)<=0:raise ValueError("No monotonic clock")
                if limit==1:base=median(times)
                mask=0
                for r in cur:
                    if not 1<=int(r["active"])<=int(r["lanes"])<=limit:
                        raise ValueError("Invalid participant count")
                    mask|=int(r["cpu_mask"])
                results.append(dict(kernel=name,bytes=size,limit=limit,median_ms=round(median(times),5),
                        speedup=round(base/median(times),3),active_max=max(int(r["active"]) for r in cur),
                        cpus_sampled=mask,median_cpu_ms=round(median(int(r["cpu_ns"]) for r in cur)/1e6,5)))
    return results


def execute(binary):
    from phone_test import device
    phone,info=device()
    if info["model"]!="2311DRK48I":raise SystemExit("Unexpected model")
    if phone("shell","pidof com.poiopro.orinative || true"):
        raise SystemExit("Leave an active session untouched")
    def battery():
        return int(phone("shell","dumpsys battery | grep temperature:").split()[-1])/10
    before=battery()
    folder="/data/local/tmp/ori-jobs-"+uuid.uuid4().hex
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
    return output,dict(sha256=digest,model=info["model"],battery_c=[before,battery()]),folder[-12:]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--device",action="store_true")
    a=p.parse_args()
    binary=OUT/"boot/test-native-jobs"
    binary.parent.mkdir(parents=True,exist_ok=True)
    subprocess.run([*CC,"-D_GNU_SOURCE=1","-fno-strict-aliasing","-fwrapv","-ffp-contract=off","-Werror=format",
                    ROOT/"tools/test_native_jobs.c","-llog","-o",binary],check=True)
    if not a.device:return
    output,report,tag=execute(binary)
    report["results"]=summarize(output)
    data=OUT/"managed/device-runs"
    data.mkdir(exist_ok=True,parents=True)
    path=data/("native-jobs-"+tag)
    path.with_suffix(".csv").write_text(output+"\n",encoding="utf8")
    path.with_suffix(".json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(path)
    for row in report["results"]:
        if row["limit"]==8:print(row["kernel"],row["bytes"],row["median_ms"],row["speedup"],row["active_max"],hex(row["cpus_sampled"]))


if __name__=="__main__":main()
