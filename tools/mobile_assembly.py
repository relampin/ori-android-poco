"""Optimize translated units sampled on the device. Preserve the baseline."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
import hashlib,json,re,subprocess
from boot import BIN,FLAGS,SRC,OUT
from build import FW
from mobile_unity import low, digest
from hot_unity import exports

source=OUT/"managed"
dest=source/"assembly-mobile"
# PC or LR in the captured extended run on this build.
sampled=[180,358,360,531,1180,1375,1469]
# At least two CPU samples in the same 390 frames of the visible swamp.
# Keep all previously optimized chunks, including the split unit 360.
gameplay=[
    114,129,133,137,140,141,243,244,269,272,313,346,
    359,374,378,379,393,410,415,423,429,433,440,457,
    458,467,471,490,491,493,515,532,544,545,550,554,
    562,565,566,567,575,598,600,601,602,605,631,632,
    643,646,653,664,671,673,679,696,726,740,748,751,
    825,840,846,848,883,889,890,1147,1172,1177,1178,1179,
    1185,1232,1292,1293,1294,1297,1356,1358,1366,1381,1387,1392,
    1416,1438,1506,1513,
]
sampled=sorted(set(sampled+gameplay))
opts=["-O1","-fhosted","-fno-strict-aliasing","-fwrapv","-ffp-contract=off"]
def link(args,output):
    path=dest/output
    tmp=path.with_suffix(".tmp")
    rsp=path.with_suffix(".rsp")
    rsp.write_text("\n".join('"'+p.resolve().as_posix()+'"' for p in args))
    subprocess.run([BIN/"ld.lld.exe","-r","-o",tmp,"@"+str(rsp)],check=True,**low)
    tmp.replace(path)
    return path
def run():
    dest.mkdir(exist_ok=True)
    options=[*FLAGS,*opts,"-I",SRC,"-I",source]
    headers=[source/"imports.h",SRC/"boot.h",BIN/"clang.exe",*sorted((FW/"runtime").glob("*.h"))]
    seed="".join(map(digest,headers))+str(options)
    def compile_one(src):
        path=dest/src.with_suffix(".o").name
        tmp=path.with_suffix(".tmp")
        info=path.with_suffix(".json")
        key=hashlib.sha256((digest(src)+seed).encode()).hexdigest()
        if info.exists() and path.exists() and json.loads(info.read_text())==[key,digest(path)]:return path
        subprocess.run([*options,"-c",src,"-o",tmp],check=True,**low)
        tmp.replace(path)
        info.write_text(json.dumps([key,digest(path)]))
        return path
    groups={}
    for i in sampled:
        name=f"chunk_{i:04d}"
        path=source/(name+".c")
        if i!=360:
            groups[name]=[path]
            continue
        # Large file. Compile groups of independent functions in parallel.
        data=path.read_bytes()
        starts=[m.start() for m in re.finditer(rb"(?m)^void F_\w+\(CPU \*c\) \{",data)]
        if len(starts)!=96:raise ValueError("Unexpected translations")
        parts=[]
        first=starts[0]
        for end in starts[1:]+[len(data)]:
            if end-first<2000000 and end!=len(data):continue
            piece=dest/f"{name}_part{len(parts)}.c"
            piece.write_bytes(data[:starts[0]]+data[first:end])
            parts.append(piece)
            first=end
        groups[name]=parts
    jobs=sorted([p for g in groups.values() for p in g],key=lambda p:-p.stat().st_size)
    outputs={}
    with ThreadPoolExecutor(max_workers=8) as pool:
        work={pool.submit(compile_one,p):p for p in jobs}
        for task in as_completed(work):
            outputs[work[task]]=task.result()
            print(len(outputs),"/",len(jobs),work[task].name,flush=True)
    replacements={}
    before=after=symbols=0
    for name,parts in groups.items():
        obj=outputs[parts[0]] if len(parts)==1 else link([outputs[p] for p in parts],name+".o")
        old=source/obj.name
        original=exports(old)
        if not original or exports(obj)!=original:raise ValueError("ABI mismatch "+name)
        before+=old.stat().st_size
        after+=obj.stat().st_size
        symbols+=len(original)
        replacements[obj.name]=obj
    names=(source/"objects.rsp").read_text().splitlines()
    if not set(replacements)<=set(names) or len(set(names))!=len(names):raise ValueError("Object list")
    linked=link([source/"tables.o",*(replacements.get(n,source/n) for n in names)],"assembly.o")
    if exports(linked)!=exports(source/"assembly.o"):raise ValueError("Linked assembly symbols changed")
    report=dict(units=sampled,symbols=symbols,before=before,after=after,sha256=digest(linked))
    (dest/"report.json").write_text(json.dumps(report,indent=2))
    print(report)
if __name__=="__main__":run()
