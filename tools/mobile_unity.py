"""Build the existing Unity translation units in a separate, resumable directory."""
import hashlib, json, os, subprocess, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from hot_unity import source, hot, opts, exports
from boot import SRC, FLAGS, BIN, OUT
from build import FW

mobile=OUT/"managed/unity-mobile"
low={"creationflags":getattr(subprocess,"BELOW_NORMAL_PRIORITY_CLASS",0)}
def digest(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest() if hasattr(hashlib,"file_digest") else hashlib.sha256(f.read()).hexdigest()

def run():
    mobile.mkdir(parents=True,exist_ok=True)
    names=(source/"objects.rsp").read_text().splitlines()
    if len(set(names))!=len(names) or not names:raise ValueError("Object list")
    dependencies=[source/"imports.h",SRC/"boot.h",*sorted((FW/"runtime").glob("*.h")),BIN/"clang.exe"]
    seed="".join(digest(p) for p in dependencies)
    def build(name):
        base=source/name
        src=base.with_suffix(".c")
        obj=mobile/name
        tmp=obj.with_suffix(".tmp")
        meta=obj.with_suffix(".json")
        opt=opts if int(obj.stem.split("_")[-1]) in hot else ["-O1",*opts[1:]]
        cmd=[*FLAGS,*opt,"-I",SRC,"-c",src,"-o",tmp]
        key=hashlib.sha256((seed+digest(src)+digest(base)+str(cmd)).encode()).hexdigest()
        if meta.exists() and obj.exists():
            old=json.loads(meta.read_text())
            if old["src"]==key and digest(obj)==old["obj"]:return old
        subprocess.run(cmd,check=True,**low)
        expected=exports(base)
        if exports(tmp)!=expected:raise RuntimeError("Export mismatch "+name)
        row=dict(src=key,obj=digest(tmp),exports=len(expected),before=base.stat().st_size,after=tmp.stat().st_size,level=opt[0])
        tmp.replace(obj)
        meta.write_text(json.dumps(row))
        return row
    start=time.monotonic()
    rows={}
    ordered=sorted(names,key=lambda n:(source/n).stat().st_size,reverse=True)
    with ThreadPoolExecutor(max_workers=6) as pool:
        tasks={pool.submit(build,n):n for n in ordered}
        for job in as_completed(tasks):
            rows[tasks[job]]=job.result()
            if len(rows)%20==0 or len(rows)==len(names):
                print(len(rows),"/",len(names),"in",round(time.monotonic()-start),"seconds",flush=True)
    (mobile/"objects.rsp").write_text("\n".join(names))
    subprocess.run([BIN/"ld.lld.exe","-r","-o","code.tmp","@objects.rsp"],cwd=mobile,check=True,**low)
    tmp=mobile/"code.tmp"
    if exports(tmp)!=exports(source/"code.o"):raise RuntimeError("Linked exports changed")
    summary=dict(chunks=len(rows),symbols=sum(row["exports"] for row in rows.values()),
                 before=(source/"code.o").stat().st_size,after=tmp.stat().st_size,sha256=digest(tmp))
    tmp.replace(mobile/"code.o")
    (mobile/"report.json").write_text(json.dumps(summary,indent=2))
    print(summary)
if __name__=="__main__":run()
