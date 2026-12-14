"""Build an isolated, complete dispatch table for the user's UnityPlayer DLL."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib, shutil, sys, subprocess, re, json
from boot import FLAGS, GAME, MODULES, BIN, SRC, OUT
from build import FW
sys.path.insert(0,str(FW/"tools"))
import recomp64 as rc

dest=OUT/"coverage"/"unity"
image,digest,base,_=MODULES["unityplayer"]
image=GAME/image

def init():
    if hashlib.sha256(image.read_bytes()).hexdigest()!=digest: raise RuntimeError("Build mismatch")
    tr=rc.Translator(str(image),base)
    tr.funcs_set=set(tr.funcs)
    tr.funcs=tr.funcs_set
    rc.TR=tr

def compile_one(name):
    src=dest/(name+".c")
    obj=dest/(name+".o")
    tmp=obj.with_suffix(".tmp")
    subprocess.run([*FLAGS,"-O0","-I",SRC,"-c",src,"-o",tmp],check=True)
    tmp.replace(obj)

def generate(index):
    # Split by virtual address. Each worker owns a small translation unit.
    name=f"chunk_{index:04}"
    src=dest/(name+".c")
    obj=dest/(name+".o")
    status=dest/(name+".json")
    group=sorted(rc.TR.funcs)[index*96:(index+1)*96]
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
    (dest.parent/"assembly").mkdir(exist_ok=True)
    for file in ["launcher.o","assembly/assembly.o"]:
        shutil.copy2(OUT/"boot"/file,dest.parent/file)
    shutil.copy2(OUT/"boot/unity/assembly.h",dest/"assembly.h")
    head=(OUT/"boot/unity/funcs.h").read_text()
    (dest/"imports.h").write_text(re.sub(r"^void F_[^\n]+\n","",head,flags=re.M))
    with ProcessPoolExecutor(max_workers=8,initializer=init) as pool:
        jobs=[pool.submit(generate,i) for i in range(640)]
        init()
        tr=rc.TR
        pe=tr.pe
        assert len(tr.funcs)<=len(jobs)*96
        names=[]
        covered=set()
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
    rc.write_module_tables(str(dest),"unityplayer",pe,sorted(set(pe.iat.values())))
    tables=(dest/"tables.c").read_text().split("void rt_register_module_tls")[0].split("void I_unityplayer_dll_")[0]
    (dest/"tables.c").write_text(tables,encoding="utf8")
    with (dest/"funcs.h").open("w") as out:
        out.write('#include "imports.h"\n')
        for a in sorted(covered): out.write(f"void F_{a:x}(CPU *c);\n")
    shutil.copy2(OUT/"boot/unity/layout.h",dest/"layout.h")
    compile_one("tables")
    (dest/"objects.rsp").write_text("\n".join(n+".o" for n in sorted(names)))
    subprocess.run([BIN/"ld.lld.exe","-r","-o","code.o","@objects.rsp"],cwd=dest,check=True)
    print("Covered",len(covered),"addresses. Explicit unsupported sites",problems,flush=True)
if __name__=="__main__": build()
