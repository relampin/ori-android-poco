"""Compare the optimized compiler IR with and without RCpc, per worker batch.

This isolates the target option at each variant's optimization level. It
does not compare against inlining or optimization levels of the older APK.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import re
import subprocess

from mobile_wide import (FOLDERS,FLAGS,SRC,WORK,EXPECTED,emit,low,opts,
                         pieces,select)


def compare(batch):
    module,opt,index,part=batch
    code=emit(part).encode()
    def ir(march):
        cmd=[*FLAGS,opt,*opts[1:],"-march="+march,"-I",SRC,"-I",FOLDERS[module],
             "-S","-emit-llvm","-x","c","-","-o","-"]
        raw=subprocess.check_output(cmd,input=code,**low)
        names=re.findall(rb"^define .*?@ori_wide_(F_[a-f0-9]+)\(",raw,re.M)
        assert sorted(s.decode() for s in names)==sorted(k for k,_ in part)
        # Keep all instructions, metadata, aliases and attributes. Only
        # the requested feature in target-features may differ.
        expected= b"+rcpc" if "+" in march else None
        flags=re.findall(rb'"target-features"="([^"]*)"',raw)
        if not flags or any((b"+rcpc" in f.split(b","))!=bool(expected) for f in flags):
            raise ValueError("Unexpected target features")
        def normalize(m):
            return b'"target-features"="'+b",".join(x for x in m[1].split(b",") if x!=b"+rcpc")+b'"'
        return re.sub(rb'"target-features"="([^"]*)"',normalize,raw)
    base=ir("armv8-a")
    trial=ir("armv8-a+rcpc")
    if trial!=base:
        for i,(a,b) in enumerate(zip(base.splitlines(),trial.splitlines())):
            if a!=b:
                raise ValueError((module,opt,index,i,a[:140],b[:140]))
        raise ValueError("Unexpected IR size")
    return dict(module=module,level=opt,batch=index,functions=len(part),
                acquires=base.count(b" acquire,"),releases=base.count(b" release,"),
                sha256=hashlib.sha256(base).hexdigest())


if __name__=="__main__":
    groups,selected=select()
    with ThreadPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(compare,pieces(groups)))
    count=sum(r["functions"] for r in results)
    assert count==len(selected)
    totals={k:sum(r[k] for r in results) for k in ("acquires","releases")}
    assert min(totals.values())>0
    (WORK/"ir.json").write_text(json.dumps(dict(profile=EXPECTED,checks=results),indent=2))
    print(count,"functions in",len(results),"batches with matching optimized IR",totals)
