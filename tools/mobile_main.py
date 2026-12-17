"""Gate a second code path for the measured task-0 routine from unit 330."""
import re
import subprocess
import lief
from boot import BIN,FLAGS,SRC
from mobile_logic import COPY,original,specialize
from mobile_pair import fragment
from mobile_rcpc import instructions
from mobile_unity import mobile,opts,source,exports,low

BASE="ori_main_base"
FAST="ori_main_rcpc"


def candidate():
    text=specialize(original(330),330)
    if text.count(COPY)!=2:raise ValueError("Check callers in unit 330")
    body=fragment(text,COPY)
    # Retain the declarations and imports; no local implementations.
    head=text[:text.index(" {\n",text.index("void F_"))].rsplit("\n",1)[0]
    return head+"\n"+body.replace(COPY,FAST)+"\n"


def gate():
    return f"""
#include "imports.h"
#include "managed/logic_trial.h"
extern void {BASE}(CPU *);
extern void {FAST}(CPU *);
void {COPY}(CPU *c){{
    if(__builtin_expect(ori_logic_active&1024u,0)){{
        ori_main_ran=1;
        {FAST}(c);
    }}else {BASE}(c);
}}
"""


def relocs(obj,name):
    out=subprocess.check_output([BIN/"llvm-objdump.exe","-r",obj],text=True)
    section=out.split("RELOCATION RECORDS FOR [.text."+name+"]:",1)[1].split("\n\n",1)[0]
    return re.findall(r"([0-9a-f]+)\s+(R_AARCH64_\w+)\s+(\S+)",section)


def build(obj):
    ref,alt,dispatch,out=[mobile/("main-"+x+".o") for x in ("base","rcpc","gate","330")]
    cc=[*FLAGS,"-O1",*opts[1:],"-I",SRC,"-I",source,"-c","-x","c","-"]
    subprocess.run([*cc,"-march=armv8-a+rcpc","-o",alt],input=candidate(),check=True,text=True,**low)
    a=instructions(obj,COPY)
    # Clang scheduled four pairs of independent operations in the other
    # order. Restore the exact reference order before verifying every
    # instruction and relocation, including the two byte loads.
    image=lief.parse(str(alt))
    section=image.get_section(".text."+FAST)
    raw=bytearray(alt.read_bytes())
    for off in (0x1a0,0x1b0,0xd9c,0x18bc):
        i=section.offset+off
        raw[i:i+8]=raw[i+4:i+8]+raw[i:i+4]
    alt.write_bytes(raw)
    b=instructions(alt,FAST)
    if len(a)!=2230 or sum("ldapr" in l for l in b)!=151 or a!=[l.replace("ldapr","ldar") for l in b]:
        raise ValueError("Unexpected changes outside 151 acquire loads")
    if not relocs(obj,COPY) or relocs(obj,COPY)!=relocs(alt,FAST):
        raise ValueError("Unexpected main relocation")
    subprocess.run([*cc,"-o",dispatch],input=gate(),text=True,check=True,**low)
    subprocess.run([BIN/"llvm-objcopy.exe","--redefine-sym",COPY+"="+BASE,
                    "--rename-section",".text."+COPY+"=.text."+BASE,obj,ref],check=True,**low)
    subprocess.run([BIN/"ld.lld.exe","-r","-o",out,ref,alt,dispatch],check=True,**low)
    if exports(out)!=sorted(exports(obj)+[BASE,FAST]) or instructions(out,BASE)!=a or instructions(out,FAST)!=b:
        raise ValueError("Wrong symbols or main function changed")
    print("330 verified 2230 instructions, 151 RCpc loads, matching relocations")
    return out
