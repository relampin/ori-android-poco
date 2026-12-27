"""Compare the task-0 scan bodies in isolation on a POCO, with no APK changes."""
import argparse
import json
from pathlib import Path
from statistics import median
import subprocess
from tempfile import TemporaryDirectory

from build import OUT
from mobile_scan import build, candidate, FAST, FLAGS, opts, SRC, source
from mobile_wide import WORK
from poco_native_jobs import execute

MODES=("base","wide","batched","ordered_miss","private_miss","ordered_peel")


def compile_test(exe):
    with TemporaryDirectory() as tmp:
        path=Path(tmp)
        scan=build(scratch=path)
        extra=[]
        for name in MODES[3:]:
            code=candidate(skip_misses=True,ordered=name.startswith("ordered"),
                           peel=name=="ordered_peel").replace(FAST,name)
            obj=path/(name+".o")
            subprocess.run([*FLAGS,*opts,"-I",SRC,"-I",source,"-c","-x","c","-","-o",obj],
                           input=code,text=True,check=True)
            extra.append(obj)
        subprocess.run([*FLAGS,*opts,"-I",SRC,"-Wl,--gc-sections",Path(__file__).with_name("test_scan323.c"),
                        scan,WORK/"unity-O2-0.o",*extra,"-o",exe],check=True)


def summarize(data):
    samples=iter(data)
    for n in (32,128,1024,4096):
        for skew in (0,4):
            for hit in (-1,0,n-1):
                times={name:[] for name in MODES}
                for r in range(2*len(MODES)):
                    for j in range(len(MODES)):
                        mode=(r//2+(len(MODES)-1-j if r%2 else j))%len(MODES)
                        row=next(samples,None)
                        count=3000 if hit==0 else 150000//n+120
                        if not row or len(row)!=7 or row[:6]!=[n,skew,hit,r,mode,count] or row[6]<=0:
                            raise ValueError("Unexpected scan sample")
                        times[MODES[mode]].append(row[6]/count)
                yield dict(items=n,offset=skew,hit=hit,cpu_ns={k:round(median(v),2) for k,v in times.items()})
    if next(samples,None) is not None:
        raise ValueError("Extra scan samples")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device",action="store_true")
    args=parser.parse_args()
    exe=OUT/"boot/test-scan323"
    exe.parent.mkdir(parents=True,exist_ok=True)
    compile_test(exe)
    if args.device:
        from phone_test import device
        phone,_=device()
        if (int(phone("shell","dumpsys battery | grep temperature:").split()[-1])>=445 or
                int(phone("shell","dumpsys thermalservice | grep 'Thermal Status:' | head -1").split()[-1])>=2):
            raise SystemExit("Wait for the POCO to cool down")
        output,meta,tag=execute(exe)
        data=[list(map(int,line.split(","))) for line in output.splitlines()]
        results=list(summarize(data))
        report=OUT/"managed/device-runs"/("scan323-"+tag+".json")
        report.write_text(json.dumps(dict(meta,rows=data,results=results),indent=2),encoding="utf8")
        print(report,meta)
        for row in results:
            if row["items"]==1024:print(row)
