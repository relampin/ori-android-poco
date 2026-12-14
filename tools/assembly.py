"""Compile the PE attachment path of the local IL2CPP module for ARM64."""
from boot import GAME, MODULES, B, FLAGS, BIN, SRC
from build import FW
from pathlib import Path
import hashlib, json, re, subprocess, sys, struct

sys.path.insert(0,str(FW/"tools"))
import recomp64 as rc

file,digest,base,_=MODULES["gameassembly"]
image=GAME/file
if hashlib.sha256(image.read_bytes()).hexdigest()!=digest: raise SystemExit("GameAssembly build mismatch")
dest=B/"assembly"
dest.mkdir(parents=True,exist_ok=True)
(B/"unity").mkdir(exist_ok=True)
tr=rc.Translator(str(image),base)
rc.TR=tr
tr.funcs=tr.funcs_set=set(tr.funcs)
pe=tr.pe
assert pe.tls and not pe.tls["callbacks"] and pe.tls["end"]-pe.tls["start"]+pe.tls["zero"]<=4096
assert pe.base==base and pe.size<0x6000000
print("Discovered",len(tr.funcs),"functions",len(pe.relocs),"relocations",flush=True)
seeds={pe.entry}
verified="--verified" in sys.argv
record=Path(__file__).with_name("assembly-08.txt") if verified else dest/"selected.txt"
if verified and not record.exists(): raise SystemExit("Missing pinned GameAssembly map")
if record.exists(): seeds.update(int(v,16) for v in record.read_text().split())
if not verified:
    # Static initializer pointers in the validated DLL's CRT tables.
    data=image.read_bytes()
    for lo,hi in [(0x3256aa0,0x3256ab0),(0x3256ab8,0x3256d50),
                  (0x3256d60,0x3256d90),(0x3256db0,0x3256dc8),(0x325f8a0,0x325f9a0)]:
        for addr, in struct.iter_unpack("<Q",data[lo:hi]):
            if addr: seeds.add(addr+pe.delta)
    # Win64 CRT locale table stores a code address after two data pointers.
    for offset in range(0x325c7e0,0x325c859,24):
        seeds.add(struct.unpack_from("<Q",data,offset)[0]+pe.delta)
    if "--indirect" in sys.argv:
        for source in dest.glob("code_*.c"):
            refs={int(x,16) for x in re.findall(r"\(uint64_t\)\(0x(1622[a-f0-9]+)ull\)",source.read_text())}
            seeds.update(refs & tr.funcs)
    seeds.update(addr for name,addr in pe.exports.items() if name.startswith("il2cpp_"))
    # The runtime allocator exposes eight code pointers in its dispatch table.
    for offset in range(0x46908d0,0x4690910,8):
        seeds.add(struct.unpack_from("<Q",data,offset)[0]+pe.delta)
seeds.update(int(x,16) for x in sys.argv[1:] if not x.startswith("--"))
if not seeds<=tr.funcs: raise SystemExit("Unknown entry in assembly selection")
cache={}
def build():
    front=seeds.copy()
    for depth in range(1 if verified else 9):
        fresh=sorted((front & tr.funcs)-cache.keys())
        if depth: fresh=fresh[:80]
        if not fresh: break
        bodies,unsupported,_=rc._work(fresh)
        if unsupported: print("Unsupported in selection",unsupported,flush=True)
        cache.update(zip(fresh,bodies))
        front={int(x,16) for body in bodies for x in re.findall(r"\bF_([a-f0-9]+)\(",body)}
    tr.funcs_set=set(cache)
    rc.write_module_tables(str(dest),"gameassembly",pe,sorted(set(pe.iat.values())))
    tr.funcs_set=tr.funcs
    tables=(dest/"tables.c").read_text().split("void rt_register_module_tls")[0]
    (dest/"tables.c").write_text(tables,encoding="ascii")
    meta=[pe.tls["start"],pe.tls["end"],pe.tls["index"],image.stat().st_size]
    layout="".join(f"#define ASSEMBLY_{k} 0x{v:x}ull\n" for k,v in zip(
        ["TLS_START","TLS_END","TLS_INDEX","FILE_SIZE"],meta))
    exports=sorted((name,addr) for name,addr in pe.exports.items() if name.startswith("il2cpp_"))
    assert all(re.fullmatch(r"il2cpp_\w+",name) and pe.is_code(addr) for name,addr in exports)
    layout+="#ifdef ASSEMBLY_EXPORTS\nstatic const struct {const char *name; uint64_t addr;} managed_exports[]={\n"
    layout+="".join(f'{{"{name}",0x{addr:x}ull}},\n' for name,addr in exports)+"};\n#endif\n"
    (B/"unity"/"assembly.h").write_text(layout,encoding="ascii")
    calls={int(x,16) for body in cache.values() for x in re.findall(r"\bF_([a-f0-9]+)\(",body)}
    with (dest/"funcs.h").open("w") as out:
        out.write('#pragma once\n#include "cpu.h"\n#include "boot.h"\n')
        for a in sorted(calls|cache.keys()): out.write(f"void F_{a:x}(CPU *c);\n")
        for n in sorted(set(pe.iat.values())): out.write(f"void I_{rc.cname(n)}(CPU *c);\n")
        out.write('void rt_eh_site(CPU *c);\n#define rt_setjmp_site(c) boot_stop(BAD_STATE,"setjmp",c->fn,0)\n')
    prefix='#include "funcs.h"\n'
    (dest/"pending.c").write_text(prefix+"".join(
        f'void F_{a:x}(CPU *c) {{ missing_func(c,0x{a:x}ull,c->fn); }}\n' for a in sorted(calls-cache.keys())))
    units=["tables","pending"]
    for i in range(0,len(cache),80):
        unit=f"code_{i//80}"
        units.append(unit)
        rc.write_if_changed(str(dest/(unit+".c")),prefix+"\n".join(list(cache.values())[i:i+80]))
    from assembly_objects import link
    link(dest,units)
    (dest/"selected.txt").write_text("".join(f"{a:x}\n" for a in sorted(cache)),encoding="ascii")
    print("Compiled",len(cache),"exports",len(exports),"pending",len(calls-cache.keys()),flush=True)

rounds=next((int(x.split("=")[1]) for x in sys.argv[1:] if x.startswith("--rounds=")),12)
if not 1<=rounds<=12: raise SystemExit("Use --rounds=1 to --rounds=12")
for attempt in range(rounds):
    build()
    if "--compile-only" in sys.argv: break
    if "--probe" in sys.argv:
        from probe_native import probe
        fields=probe().split("|")
        result={"detail":fields[1],"extra":fields[3]}
    else:
        import unity_boot
        unity_boot.test()
        result=json.loads((B/"unity-stop.json").read_text())
    if verified or result["detail"] not in ("dispatch","missing"): break
    target=int(result["extra"],16)
    if target not in tr.funcs or target in cache: break
    seeds.add(target)
    if result["detail"]=="dispatch":
        # Pick up adjacent entries from short, contiguous pointer tables.
        # Never treat an unverified offset as the start of a function.
        pointer=struct.pack("<Q",target-pe.delta)
        at=data.find(pointer)
        if at>=0 and at%8==0 and data.find(pointer,at+8)<0:
            for direction in (-8,8):
                for i in range(1,13):
                    off=at+i*direction
                    if off<0 or off+8>len(data): break
                    neighbor=struct.unpack_from("<Q",data,off)[0]+pe.delta
                    if neighbor not in tr.funcs: break
                    seeds.add(neighbor)
