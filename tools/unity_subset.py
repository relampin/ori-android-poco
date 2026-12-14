"""Compile only the startup call graph, with explicit stops at unresolved calls."""
from boot import GAME, MODULES, B, FLAGS, BIN
from build import FW
import hashlib, re, sys, subprocess, struct
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0,str(FW/"tools"))
import recomp64 as rc

file,digest,base,_=MODULES["unityplayer"]
image=GAME/file
if hashlib.sha256(image.read_bytes()).hexdigest()!=digest: raise SystemExit("Build mismatch")
dest=B/"unity"
dest.mkdir(exist_ok=True,parents=True)
tr=rc.Translator(str(image),base)
tr.funcs_set=set(tr.funcs)
tr.funcs=tr.funcs_set
rc.TR=tr
pe=tr.pe
enter=pe.exports["UnityMain"]
fixed = "--verified" in sys.argv
frontier = "--frontier" in sys.argv
focused = "--focus" in sys.argv or frontier
snapshot = "--snapshot" in sys.argv or fixed
seeds={pe.entry,enter,0x1611a7a74,0x1611cc584,0x16120a3e0,0x1611a7c8c,0x1611f5de4,0x1611f5e70,
       *(int(x,16) for x in sys.argv[1:] if not x.startswith("--"))}
# Indirect and deep calls encountered by the previous run of DllMain.
seeds.update([0x1611f611c,0x1611f619c,0x161201510,0x161200484,0x1611f50f0,0x1611fb380,
              0x1611df1b8,0x1611dbbc8,0x1611eb198,0x1611eb190,0x16008e90c,0x1606478a0,
              0x1611fe754,0x1611a7904,0x1611a7974,0x1611aa204,0x1611a89bc,0x1611aa1e0])
history=dest/"extra-seeds.txt"
seeds.update(int(x,16) for x in Path(__file__).with_name("unity-02.txt").read_text().split())
baseline=set(int(x,16) for x in Path(__file__).with_name("unity-02.txt").read_text().split())
if not snapshot and history.exists():
    seeds.update(int(s,16) for s in history.read_text().split() if int(s,16) in tr.funcs_set)
# The MSVC startup sequence dispatches its initializers via a read-only array.
# These offsets are tied to the hash above. Resolve code pointers after rebasing.
for (addr,) in struct.iter_unpack("<Q",pe.read(0x16141beb0,32*8)):
    if addr in tr.funcs_set: seeds.add(addr)
for (addr,) in struct.iter_unpack("<Q",pe.read(0x161217da0,16*8)):
    if addr in tr.funcs_set: seeds.add(addr)
constructors=[a for a, in struct.iter_unpack("<Q",pe.read(0x161212088,2977*8))]
assert all(pe.is_code(a) for a in constructors)
print("Unique initialization routines:",len(set(constructors)),flush=True)
cache={}
retained=set()
last=dest/"tables.c"
if not snapshot and last.exists():
    retained.update(int(x,16) for x in re.findall(r"\{0x[0-9a-f]+ull, F_([a-f0-9]+)\}",last.read_text()))
    retained.intersection_update(tr.funcs_set)
if focused and not snapshot:
    retained.update(int(s,16) for s in Path(__file__).with_name("unity-09.txt").read_text().split())
    # Nearby relocated code pointers often form small virtual method tables.
    # Stop at gaps and data, and ignore high fan-out targets shared by tables.
    slots={}
    for slot in pe.relocs:
        target=int.from_bytes(pe.read(slot,8),"little")
        if target in tr.funcs_set: slots[slot]=target
    def neighbors(target):
        origins=[p for p,v in slots.items() if v==target]
        if len(origins)>4: return set()
        result=set()
        for origin in origins:
            for step in (-8,8):
                for n in range(1,9):
                    adjacent=origin+step*n
                    if adjacent not in slots: break
                    result.add(slots[adjacent])
        return result-retained
    for arg in sys.argv[1:]:
        if not arg.startswith("--"): seeds.update(neighbors(int(arg,16)))
# In focused runs the existing translation units already contain the C bodies
# for this exact DLL. Only reuse units newer than the translator and its inputs.
if focused and retained and not snapshot:
    inputs=[image, *Path(rc.__file__).parent.glob("*.py")]
    cutoff=max(x.stat().st_mtime_ns for x in inputs)
    starts=re.compile(r"^void F_([a-f0-9]+)\(CPU \*c\) \{",re.M)
    for source in [*dest.glob("part_*.c"), *dest.glob("init_*.c")]:
        if source.stat().st_mtime_ns<cutoff: continue
        unit=source.read_text()
        matches=list(starts.finditer(unit))
        if not matches or unit[:matches[0].start()]!='#include "funcs.h"\n': continue
        for i,match in enumerate(matches):
            addr=int(match[1],16)
            if addr not in retained: continue
            end=matches[i+1].start()-1 if i+1<len(matches) else len(unit)
            body=unit[match.start():end]
            if body.endswith("\n}"): cache[addr]=body
    print("Reusing",len(cache),"translated functions",flush=True)
    if frontier and (dest/"startup.c").exists():
        # Translate the whole outstanding direct frontier once, not once per stop.
        pending={int(x,16) for x in re.findall(r"void F_([a-f0-9]+)",(dest/"startup.c").read_text())}
        retained.update(pending & tr.funcs_set)
        print("Direct targets",len(pending & tr.funcs_set),flush=True)
def build(seeds,collect_only=False):
    done={}
    front=seeds
    for level in range(12):
        remaining=(front & tr.funcs_set) - done.keys()
        if level>=4:
            remaining={a for a in remaining if a >= 0x1611a7000}
        selected=sorted(remaining)[:200]
        if level==0 and not snapshot:
            selected=sorted(set(selected) | (remaining-retained))
        if not selected: break
        fresh=[a for a in selected if a not in cache]
        new_code,unsupported,_=rc._work(fresh)
        cache.update(zip(fresh,new_code))
        bodies=[cache[a] for a in selected]
        if unsupported: print(level,unsupported,flush=True)
        done.update(zip(selected,bodies))
        front={int(x,16) for body in bodies for x in re.findall(r"\bF_([a-f0-9]+)\(",body)}
        if not front: break
    # Include every initializer without forcing the whole engine into this test.
    # Keep objects separate so retries only rebuild the immediate dependencies.
    initializers=sorted(set(constructors) & tr.funcs_set)
    fresh=[a for a in initializers if a not in cache]
    for i in range(0,len(fresh),200):
        part=fresh[i:i+200]
        bodies,unsupported,_=rc._work(part)
        cache.update(zip(part,bodies))
    for a in initializers: done[a]=cache[a]
    required={int(x,16) for a in initializers for x in re.findall(r"\bF_([a-f0-9]+)\(",done[a])}
    for level in range(3):
        batch=sorted((required & tr.funcs_set)-done.keys())[:180]
        fresh=[a for a in batch if a not in cache]
        bodies,unsupported,_=rc._work(fresh)
        cache.update(zip(fresh,bodies))
        for a in batch: done[a]=cache[a]
        required={int(x,16) for a in batch for x in re.findall(r"\bF_([a-f0-9]+)\(",done[a])}
    # Expand the previously verified selection monotonically. The limits above
    # constrain exploration only and must never evict an existing target.
    retained.update(done)
    if collect_only: return
    if "--callbacks" in sys.argv and not getattr(build,"registered",False):
        # Unity's factories return function pointers via RAX. Batch the ones
        # verified as code starts, then process the direct edges in small units.
        registration=re.compile(r'R_rax = \(uint64_t\)\(0x(16[01][a-f0-9]{6})ull\)')
        callbacks={int(x,16) for body in cache.values() for x in registration.findall(body)}
        batch=sorted((callbacks & tr.funcs_set)-cache.keys())
        print("Registered targets",len(batch),flush=True)
        for i in range(0,len(batch),100):
            part=batch[i:i+100]
            bodies,unsupported,_=rc._work(part)
            cache.update(zip(part,bodies))
        retained.update(batch)
        build.registered=True
    if "--expand" in sys.argv:
        # Expand the newly requested routines, including their direct callees,
        # even when the main seed list is already longer than the boot pass.
        front=set(seeds)
        if not getattr(build,"first_pass",False):
            front.update(retained)
            build.first_pass=True
        for depth in range(4):
            fresh=sorted((front&tr.funcs_set)-cache.keys())[:180]
            if fresh:
                bodies,unsupported,_=rc._work(fresh)
                cache.update(zip(fresh,bodies))
                retained.update(fresh)
            front={int(x,16) for a in front if a in cache
                   for x in re.findall(r"\bF_([a-f0-9]+)\(",cache[a])}
            front=(front&tr.funcs_set)-cache.keys()
            if not front: break
    if fixed:
        recorded={int(s,16) for s in Path(__file__).with_name("unity-09.txt").read_text().split()}
        if not recorded<=tr.funcs_set or not set(initializers)<=recorded:
            raise RuntimeError("Saved translation map does not match this DLL")
        retained.clear()
        retained.update(recorded)
    fresh=sorted(retained-cache.keys())
    for i in range(0,len(fresh),200):
        part=fresh[i:i+200]
        bodies,unsupported,_=rc._work(part)
        cache.update(zip(part,bodies))
    done={a:cache[a] for a in sorted(retained)}
    # Code addresses loaded into registers are prospective indirect targets.
    # Include the callbacks registered by the CRT constructors too. A pointer
    # is usable only if discovery also identified it as a function boundary.
    if not snapshot and not focused:
        core=retained-set(initializers)
        indirect={int(x,16) for a in core for x in re.findall(
            r"\(uint64_t\)\(0x([a-f0-9]+)ull\)",cache[a])}
        callbacks={int(x,16) for a in initializers for x in re.findall(
            r"R_(?:rdx|r8|rcx) = \(uint64_t\)\(0x([a-f0-9]+)ull\)",cache[a])}
        extra=set()
        if not getattr(build,"expanded",False):
            extra={int(x,16) for a in core for x in re.findall(r"\bF_([a-f0-9]+)\(",cache[a])}
            build.expanded=True
        add=sorted((callbacks & tr.funcs_set)-retained)
        add+=sorted((((indirect|extra) & tr.funcs_set)-retained)-callbacks)[:768]
        for depth in range(2):
            if not add: break
            print("Callbacks" if not depth else "Dependencies",len(add),flush=True)
            for i in range(0,len(add),200):
                part=add[i:i+200]
                bodies,unsupported,_=rc._work(part)
                cache.update(zip(part,bodies))
                done.update(zip(part,bodies))
            retained.update(add)
            refs={int(x,16) for a in add for x in re.findall(r"\bF_([a-f0-9]+)\(",cache[a])}
            add=sorted((refs & tr.funcs_set)-retained)[:768]
    # Limit the generated function table to actual translations.
    tr.funcs_set=set(done)
    rc.write_module_tables(str(dest),"unityplayer",pe,sorted(set(pe.iat.values())))
    tr.funcs_set=tr.funcs
    tables=(dest/"tables.c").read_text()
    tables=tables.split("void rt_register_module_tls")[0]
    tables=tables.split("void I_unityplayer_dll_")[0]
    (dest/"tables.c").write_text(tables,encoding="utf8")
    assert pe.tls and not pe.tls["callbacks"], pe.tls
    meta=[enter,pe.tls["start"],pe.tls["end"],pe.tls["index"],pe.tls["zero"],image.stat().st_size]
    (dest/"layout.h").write_text("".join(f"#define UNITY_{k} 0x{v:x}ull\n" for k,v in zip(
        ("ENTRY","TLS_START","TLS_END","TLS_INDEX","TLS_ZERO","FILE_SIZE"),meta)),encoding="utf8")
    allcode="\n".join(done.values())
    calls={int(x,16) for x in re.findall(r"\bF_([a-f0-9]+)\(",allcode)}
    with (dest/"funcs.h").open("w") as out:
        out.write('#pragma once\n#include "cpu.h"\n#include "boot.h"\n')
        for a in sorted(calls|done.keys()): out.write(f"void F_{a:x}(CPU *c);\n")
        for n in sorted(set(pe.iat.values())): out.write(f"void I_{rc.cname(n)}(CPU *c);\n")
        out.write('void rt_eh_site(CPU *c);\n')
        out.write('#define rt_setjmp_site(c) boot_stop(BAD_STATE,"setjmp",c->fn,0)\n')
    chunks=[]
    for i in range(0,len(initializers),300):
        name=f"init_{i//300}"
        chunks.append(name)
        rc.write_if_changed(str(dest/(name+".c")), '#include "funcs.h"\n'+"\n".join(done[a] for a in initializers[i:i+300]))
    remaining=sorted(done.keys()-set(initializers))
    from itertools import groupby
    for page,group in groupby(remaining, key=lambda addr: addr >> 19):
        page_funcs=list(group)
        for i in range(0,len(page_funcs),120):
            name=f"part_{page:x}_{i//120}"
            chunks.append(name)
            rc.write_if_changed(str(dest/(name+".c")), '#include "funcs.h"\n'+"\n".join(done[a] for a in page_funcs[i:i+120]))
    with (dest/"startup.c").open("w") as out:
        out.write('#include "funcs.h"\n')
        for a in sorted(calls-done.keys()):
            out.write(f'\nvoid F_{a:x}(CPU *c) {{ missing_func(c,0x{a:x}ull,c->fn); }}\n')
    def compile_one(name):
        source=dest/(name+".c")
        obj=dest/(name+".o")
        if not obj.exists() or obj.stat().st_mtime<source.stat().st_mtime or "rt_eh_site(" in source.read_text():
            subprocess.run([*FLAGS,"-O0","-I",str(Path("android").resolve()),"-c",source,"-o",obj],check=True)
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(compile_one,["startup","tables",*chunks]))
    subprocess.run([BIN/"ld.lld.exe","-r","-o",dest/"code.o",dest/"startup.o",
                    *(dest/(n+".o") for n in chunks)],check=True)
    print("compiled",len(done),"unresolved",len(calls-done.keys()))
    
import unity_boot
import json
if not snapshot:
    build(baseline,True)
    print("Retained",len(retained),flush=True)
rounds=next((int(x.split("=")[1]) for x in sys.argv[1:] if x.startswith("--rounds=")),3 if frontier else 12)
if not 1<=rounds<=100: raise SystemExit("Use --rounds=1 to --rounds=100")
for _ in range(rounds):
    build(seeds)
    if "--probe" in sys.argv:
        from probe_native import probe
        import time
        while True:
            fields=probe().split("|")
            result={"detail":fields[1],"extra":fields[3]}
            if "--interactive" not in sys.argv or result["detail"] in ("missing","dispatch"): break
            signal=B/"probe-command.txt"
            print("Waiting for driver action",flush=True)
            deadline=time.monotonic()+360
            while not signal.exists():
                if time.monotonic()>deadline: raise SystemExit("Probe idle deadline")
                time.sleep(1)
            action=signal.read_text(encoding="utf-8-sig").strip()
            signal.unlink()
            if action=="stop": raise SystemExit(0)
            if action!="test": raise SystemExit("Unknown probe command")
    else:
        unity_boot.test()
        result=json.loads((B/"unity-stop.json").read_text())
    if snapshot or result["detail"] not in ("missing","dispatch"): break
    addr=int(result["extra"],16)
    if addr not in tr.funcs_set or addr in seeds: break
    seeds.add(addr)
    if focused and result["detail"]=="dispatch": seeds.update(neighbors(addr))
    if focused and result["detail"]=="missing":
        # Include related direct calls from the same generated wrappers.
        tag=f"F_{addr:x}(c)"
        group={int(x,16) for code in cache.values() if tag in code
               for x in re.findall(r"\bF_([a-f0-9]+)\(c\)",code)}
        seeds.update(sorted((group & tr.funcs_set)-retained)[:96])
    history.write_text("".join(f"{a:x}\n" for a in sorted(seeds)),encoding="ascii")
    print("Extending call graph",hex(addr),flush=True)

