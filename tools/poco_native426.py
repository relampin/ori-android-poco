"""Compare 426 on the POCO using synthetic arrays, without launching the game."""
import json
from statistics import median
import subprocess
import time

from build import OUT, ROOT
from mobile_pair import FLAGS, SRC, mobile
from poco_native_jobs import execute


def summarize(rows):
    expected=[(p,s,i,int(i%4 in (1,2))) for p in range(2) for s in range(2) for i in range(24)]
    if [tuple(r[:4]) for r in rows]!=expected or any(len(r)!=5 or r[4]<=0 for r in rows):
        raise ValueError("Missing, reordered or invalid benchmark sample")
    for path in range(2):
        for skew in range(2):
            ref,native=[median(t/10000 for p,s,i,m,t in rows if p==path and s==skew and m==mode)
                        for mode in range(2)]
            yield dict(path=path,skew=skew,reference=ref,native=native,
                       percent_saved=100*(1-native/ref))


if __name__=="__main__":
    exe=OUT/"boot/test-native426"
    exe.parent.mkdir(parents=True,exist_ok=True)
    subprocess.run([*FLAGS,"-fhosted","-Wl,--gc-sections","-I",SRC,ROOT/"tools/test_native426.c",
                    mobile/"pair426.o","-o",exe],check=True)
    text,meta,_=execute(exe)
    data=[list(map(int,line.split(","))) for line in text.splitlines()]
    meta.update(iterations_per_block=10000,measure="thread CPU ns per call",
                rows=data,results=list(summarize(data)))
    path=exe.parent/f"native426-251-{time.time_ns()}.json"
    path.write_text(json.dumps(meta,indent=2),encoding="utf8")
    print(path,meta["results"])
