"""Build an isolated, complete dispatch table for the user's GameAssembly DLL."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib, shutil, sys, subprocess, re, json
from boot import FLAGS, GAME, MODULES, BIN, SRC, OUT
from build import FW
sys.path.insert(0,str(FW/"tools"))
import recomp64 as rc

dest=OUT/"managed"
old=OUT/"boot/assembly"
baseline={int(x,16) for x in (old/"selected.txt").read_text().split()}
assert len(baseline)==2190
image,digest,base,_=MODULES["gameassembly"]
image=GAME/image

def init():
    if hashlib.sha256(image.read_bytes()).hexdigest()!=digest: raise RuntimeError("Build mismatch")
    tr=rc.Translator(str(image),base)
    tr.funcs_set=set(tr.funcs)
    tr.funcs=tr.funcs_set
    rc.TR=tr
    tr.new=sorted(tr.funcs_set-baseline)

def compile_one(name):
    src=dest/(name+".c")
    obj=dest/(name+".o")
    tmp=obj.with_suffix(".tmp")
    subprocess.run([*FLAGS,"-O0","-fwrapv","-ffp-contract=off","-I",SRC,"-c",src,"-o",tmp],check=True)
    tmp.replace(obj)

def generate(index):
    # Split by virtual address. Each worker owns a small translation unit.
    name=f"chunk_{index:04}"
    src=dest/(name+".c")
    obj=dest/(name+".o")
    status=dest/(name+".json")
    group=rc.TR.new[index*96:(index+1)*96]
    if not group: return None
    cutoff=max(x.stat().st_mtime_ns for x in [Path(__file__),image,*Path(rc.__file__).parent.glob("*.py"),
                                            SRC/"boot.h",FW/"runtime/cpu.h"])
    if obj.exists() and status.exists() and min(obj.stat().st_mtime_ns,status.stat().st_mtime_ns)>cutoff:
        return json.loads(status.read_text())
    code,issues,_=rc._work(group)
    bodies="\n".join(code)
    funcs={int(x,16) for x in re.findall(r"\bF_([a-f0-9]+)\(",bodies)}
    with src.open("w",encoding="utf8") as out:
        out.write('#include "imports.h"\n')
        for a in sorted(funcs): out.write(f"void F_{a:x}(CPU *c);\n")
        out.write(bodies)
    compile_one(name)
    report=[name,group,sorted(funcs-rc.TR.funcs_set),bodies.count("bad_insn(")]
    status.write_text(json.dumps(report))
    return report

def build():
    dest.mkdir(parents=True,exist_ok=True)
    head=(old/"funcs.h").read_text()
    (dest/"imports.h").write_text(re.sub(r"^void F_[^\n]+\n","",head,flags=re.M))
    with ProcessPoolExecutor(max_workers=10,initializer=init) as pool:
        jobs=[pool.submit(generate,i) for i in range(1680)]
        init()
        tr=rc.TR
        pe=tr.pe
        assert len(tr.funcs)<=len(jobs)*96
        names=[]
        sources=sorted(old.glob("code_*.opt.o"))
        assert len(sources)==(len(baseline)+79)//80
        for src in sources:
            shutil.copy2(src,dest/src.name)
            names.append(src.stem)
        covered=set(baseline)
        missing=set()
        problems=0
        for i,job in enumerate(as_completed(jobs)):
            result=job.result()
            if not result: continue
            name,group,pending,issues=result
            names.append(name)
            covered.update(group)
            missing.update(pending)
            problems+=issues
            if i%20==0: print("Translated",len(covered),"of",len(tr.funcs),flush=True)
    assert covered==tr.funcs and not missing,sorted(missing)[:10]
    rc.write_module_tables(str(dest),"gameassembly",pe,sorted(set(pe.iat.values())))
    tables=(dest/"tables.c").read_text().split("void rt_register_module_tls")[0]
    (dest/"tables.c").write_text(tables,encoding="utf8")
    with (dest/"funcs.h").open("w") as out:
        out.write('#include "imports.h"\n')
        for a in sorted(covered): out.write(f"void F_{a:x}(CPU *c);\n")

    compile_one("tables")
    (dest/"objects.rsp").write_text("\n".join(n+".o" for n in sorted(names)))
    subprocess.run([BIN/"ld.lld.exe","-r","-o","code.o","@objects.rsp"],cwd=dest,check=True)
    subprocess.run([BIN/"ld.lld.exe","-r","-o","assembly.o","tables.o","code.o"],cwd=dest,check=True)
    print("Covered",len(covered),"addresses. Explicit unsupported sites",problems,flush=True)
if __name__=="__main__": build()
