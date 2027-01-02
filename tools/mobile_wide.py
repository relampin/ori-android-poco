"""Recompile the eligible task-0 and task-11 samples, outside the baseline objects.

logic_profile.json and render_profile.json hold (translation unit, zero-based definition ordinals)
only. These come from the 720-frame, lossless POCO sample of 0.20.43. No game
source or compiled code is stored in the manifest.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess

import lief
from boot import FLAGS, SRC, BIN, OUT
from hot_unity import hot, opts, source
from mobile_unity import mobile, low, digest

PROFILE = Path(__file__).with_name("logic_profile.json")
pgo_flags=[]
profile_key=""
WORK = mobile / "task0"
# Pin the bodies and both sets of import declarations, independently of
# line endings. Fail closed if a translator changes the selected functions.
EXPECTED = "72e96efd7dacce17c1ed110e26f388d33131d6279cda9c6f2224fbf46024a97d"
DEF = re.compile(r"(?m)^void (F_[a-f0-9]+)\(CPU \*c\) \{")
EXCLUDE = re.compile(r"__atomic|__sync|asm\s*\(|_Atomic|LOCK|xchg|cmpxchg|setjmp|longjmp|__builtin_trap|[Vv]olatile|static ")
OTHER = {"F_164712800","F_1608c3ca0","F_160b0fb50","F_160b0b6b0","F_1611caa80","F_160768840"}
FOLDERS = {"unity":source, "assembly":OUT/"managed"}


def roles():
    base=json.loads(PROFILE.read_text(encoding="utf8"))
    render=json.loads(PROFILE.with_name("render_profile.json").read_text(encoding="utf8"))
    def items(profile):
        return {(m,int(unit),i) for m,groups in profile.items() for unit,indices in groups.items() for i in indices}
    a,b=items(base),items({"unity":render})
    if (len(a),len(b),len(a&b))!=(538,65,9):raise ValueError("Unexpected worker profile")
    return {k:(2048 if k in a else 0)|(4096 if k in b else 0) for k in a|b}


def select():
    profile=json.loads(PROFILE.read_text(encoding="utf8"))
    if set(profile)!=set(FOLDERS):raise ValueError("Unexpected module set")
    for module,unit,pos in roles():
        positions=profile[module].setdefault(str(unit),[])
        if pos not in positions:
            positions.append(pos)
            positions.sort()
    from mobile_continuations import ENTRIES
    # The pinned inventory excludes handlers and every owner of a Win64
    # exception or termination handler. Verify again in test_mobile_wide.
    skip=OTHER | {"F_"+n for n in ENTRIES} | set(re.findall(r"EH_FRAME\((F_[a-f0-9]+)\)",(SRC/"eh_probe.h").read_text()))
    sha=hashlib.sha256()
    seen=set()
    batches=defaultdict(list)
    names={}
    for module,folder in FOLDERS.items():
        sha.update((folder/"imports.h").read_text(encoding="utf8").encode())
        for unit,positions in sorted(profile[module].items(),key=lambda kv:int(kv[0])):
            path=folder/f"chunk_{int(unit):04d}.c"
            text=path.read_text(encoding="utf8")
            entries=list(DEF.finditer(text))
            if not entries or positions!=sorted(set(positions)):
                raise ValueError("Missing or duplicated selection in "+path.name)
            for pos in positions:
                if not 0<=pos<len(entries):raise ValueError("Index outside translation")
                match=entries[pos]
                name=match[1]
                body=text[match.start():text.index("\n}",match.start())+2]
                if name in seen or name in skip or EXCLUDE.search(body) or not re.search(r"\brd(?:8|16|32|64|x|f|d)\(",body):
                    raise ValueError("Recheck CPU profile eligibility for "+name)
                seen.add(name)
                sha.update(body.encode())
                opt="-O2" if module=="unity" and int(unit) in hot else "-O1"
                names[name]=(module,int(unit),pos)
                batches[module,opt].append((name,body))
    if len(seen)!=594 or sha.hexdigest()!=EXPECTED:
        raise ValueError("Check worker fingerprint "+sha.hexdigest())
    return batches,names


def pieces(batches):
    for (module,opt),functions in batches.items():
        part=[]
        total=0
        index=0
        for name,body in sorted(functions,key=lambda pair:-len(pair[1])):
            if part and total+len(body)>1150000:
                yield module,opt,index,part
                index+=1
                part=[]
                total=0
            part.append((name,body))
            total+=len(body)
        if part:yield module,opt,index,part


def emit(part):
    # Only rename the definition. Direct calls must re-enter the dispatch
    # after a cooperative task change, including recursive invocations.
    deps=set()
    impl=[]
    for name,body in part:
        deps.update(re.findall(r"\bF_[\da-f]+\b",body))
        impl.append(body.replace("void "+name+"(","void ori_wide_"+name+"(",1))
    return ('#include "imports.h"\n' +
            "".join("void "+n+"(CPU *);\n" for n in sorted(deps)) +
            "\n".join(impl)+"\n")


def compile_piece(arg):
    module,opt,index,part,seed=arg
    obj=WORK/f"{module}{opt}-{index}.o"
    meta=obj.with_suffix(".json")
    cc=[*FLAGS,*pgo_flags,opt,*opts[1:],"-march=armv8-a+rcpc","-I",SRC,"-I",FOLDERS[module],
        "-c","-x","c","-","-o",obj]
    code=emit(part)
    key=hashlib.sha256((code+str(cc)+seed+profile_key).encode()).hexdigest()
    if not (obj.is_file() and meta.is_file() and json.loads(meta.read_text())==[key,digest(obj)]):
        subprocess.run(cc,input=code,check=True,text=True,**low)
        meta.write_text(json.dumps([key,digest(obj)]))
    image=lief.parse(str(obj))
    results={}
    for name,_ in part:
        # LLVM may place individual functions in hot/cold sections under PGO.
        # Require the function symbol to cover exactly its own ARM64 section.
        entry="ori_wide_"+name
        symbol=image.get_symbol(entry)
        section=symbol.section if symbol is not None else None
        if (section is None or section.name not in
                {prefix+entry for prefix in (".text.",".text.hot.",".text.unlikely.")}
                or symbol.value!=0 or symbol.size!=section.size or not symbol.size or symbol.size%4):
            raise ValueError("Missing or inconsistent compiled function "+name)
        words=struct.iter_unpack("<I",bytes(section.content))
        count=sum(1 for word, in words if word & 0x3ffffc00==0x38bfc000)
        results[name]=(count,section.size)
    return obj,results


def compile_all():
    from build import FW
    WORK.mkdir(exist_ok=True)
    seed="".join(digest(p) for p in [BIN/"clang.exe",SRC/"boot.h",*sorted((FW/"runtime").glob("*.h"))])
    batches,table=select()
    args=[(*arg,seed+digest(FOLDERS[arg[0]]/"imports.h")) for arg in pieces(batches)]
    args.sort(key=lambda a:-sum(len(body) for _,body in a[3]))
    objects=[]
    stats={}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for obj,results in pool.map(compile_piece,args):
            objects.append(obj)
            stats.update(results)
    if set(stats)!=set(table):raise ValueError("Invalid worker symbol inventory")
    selected={k:table[k] for k in table if stats[k][0]}
    report=dict(fingerprint=EXPECTED,compiled=len(table),selected=len(selected),
                loads=sum(n for n,_ in stats.values()),bytes=sum(b for n,b in stats.values() if n),
                modules={m:sum(1 for a in selected.values() if a[0]==m) for m in FOLDERS})
    print("Tasks 0/11:",report,flush=True)
    (WORK/"audit.json").write_text(json.dumps(dict(report,stats=stats,table=table),indent=2))
    return objects,selected


def gate_source(selected, paired=False):
    lines=['#include "cpu.h"', '#include "managed/logic_trial.h"']
    masks=roles()
    for name,row in selected.items():
        mask=masks[row]
        bit={2048:"1u" if row[0]=="unity" else "2u",4096:"4u",6144:"(active & 4096u ? 4u : 1u)"}[mask]
        dispatch = (f"""unsigned seen=ori_wide_seen;
        ori_wide_seen=seen|{bit};
        if(seen&8u) ori_control_{name}(c);
        else ori_wide_{name}(c);""" if paired else f"""ori_wide_seen |= {bit};
        ori_wide_{name}(c);""")
        if paired:lines.append(f"extern void ori_control_{name}(CPU *);")
        lines.append(f"""
extern void __real_{name}(CPU *);
extern void ori_wide_{name}(CPU *);
void __wrap_{name}(CPU *c) {{
    unsigned active=ori_logic_active;
    if (__builtin_expect((active & {mask}u)!=0,0)) {{
        {dispatch}
    }} else __real_{name}(c);
}}""")
    return "\n".join(lines)+"\n"


def control_objects(control, selected):
    # Preserve the actual baseline object code, including its direct calls
    # through the task dispatcher. Only the alternative entry names change.
    objects, names=control
    if names!=selected:raise ValueError("Mismatched control inventory")
    mapping=WORK/"control-symbols.txt"
    mapping.write_bytes("".join(f"ori_wide_{n} ori_control_{n}\n" for n in names).encode("ascii"))
    result=[]
    for obj in objects:
        dest=WORK/("control-"+obj.name)
        subprocess.run([BIN/"llvm-objcopy.exe","--redefine-syms="+str(mapping),obj,dest],check=True)
        result.append(dest)
    return result


def build(control=None):
    objects,selected=compile_all()
    if len(selected)!=594:raise ValueError("Expected 594 RCpc variants")
    if control is not None:
        objects.extend(control_objects(control,selected))
    gate=WORK/"gates.o"
    rsp=WORK/"wrap.rsp"
    subprocess.run([*FLAGS,"-I",SRC,"-x","c","-c","-","-o",gate],
                   input=gate_source(selected,control is not None),text=True,check=True,**low)
    rsp.write_text("".join("--wrap="+n+"\n" for n in selected),encoding="ascii")
    return [*objects,gate,"-Wl,@"+str(rsp)]
