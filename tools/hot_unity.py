"""Optimize measured hot translation units, keeping baseline objects intact."""
from boot import OUT, SRC, FLAGS, BIN
from concurrent.futures import ThreadPoolExecutor
import subprocess,json,hashlib

source=OUT/"coverage/unity"
work=OUT/"managed/unity-opt"
# At least two PC samples in the long run on the Poco X6 Pro.
hot=[286,320,283,250,251,610,323,237,69,236,226,317,447,449]
opts=["-O2","-fhosted","-fno-strict-aliasing","-fwrapv","-ffp-contract=off"]
def exports(obj):
    r=subprocess.check_output([BIN/"llvm-nm.exe","--defined-only","--extern-only",obj],text=True)
    return sorted(l.split()[-1] for l in r.splitlines() if l.strip())
def compile_one(n):
    name=f"chunk_{n:04d}"
    path=source/(name+".c")
    dest=work/(name+".o")
    subprocess.run([*FLAGS,*opts,"-I",SRC,"-c",path,"-o",dest],check=True)
    base=source/dest.name
    assert exports(base)==exports(dest),name
    print(name,base.stat().st_size,dest.stat().st_size,flush=True)
    return (dest.name,hashlib.sha256(dest.read_bytes()).hexdigest())

def run():
    work.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        changed=dict(pool.map(compile_one,hot))
    objects=(source/"objects.rsp").read_text().splitlines()
    assert set(changed)<=set(objects) and len(set(objects))==len(objects)
    paths=[str((work if n in changed else source)/n) for n in objects]
    (work/"objects.rsp").write_text("\n".join('"'+p.replace(chr(92),'/')+'"' for p in paths))
    subprocess.run([BIN/"ld.lld.exe","-r","-o","code.tmp","@objects.rsp"],cwd=work,check=True)
    (work/"code.tmp").replace(work/"code.o")
    (work/"report.json").write_text(json.dumps(dict(chunks=changed,options=opts),indent=2))
if __name__=="__main__":run()
