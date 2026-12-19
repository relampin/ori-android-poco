"""Experimental RCpc pair for the cooperative main task only."""
import hashlib
import re
import subprocess
from boot import BIN, FLAGS, SRC
from mobile_logic import GATHER, original
from mobile_rcpc import instructions
from mobile_unity import source, mobile, opts, exports, low

CALLER="F_160b0fb50"
BASE="ori_pair_base"
FAST="ori_pair_caller"
LEAF="ori_pair_gather"
NATIVE="ori_pair_native"


def fragment(text,name):
    header=f"void {name}(CPU *c) {{"
    if text.count(header)!=1:raise ValueError("Unexpected pair definition")
    a=text.index(header)
    return text[a:text.index("\n}",a)+2]


def code():
    text=original(426)
    parent=fragment(text,CALLER)
    leaf=fragment(text,GATHER)
    if text.count(CALLER)!=2 or parent.count(GATHER+"(c)")!=4 or text.count(GATHER)!=6:
        raise ValueError("Recheck direct calls in 426")
    return ('#include "imports.h"\n__attribute__((noinline)) '+leaf.replace(GATHER,LEAF)+
            '\n__attribute__((noinline)) '+parent.replace(CALLER,FAST).replace(GATHER,LEAF)+'\n')


def native_code():
    parent=fragment(original(426),CALLER)
    if hashlib.sha256(parent.encode()).hexdigest()!="8cd14ba3504b575e0198d32951538c022a7a5519ebaf34753ff1d53cb2e9a0d0":
        raise ValueError("Recheck fixed-size calls and live registers in 426")
    sites=[]
    def replace(match):
        sites.append(match[1])
        # The guest never addresses the host CPU object. The parent
        # reloads only volatile GPRs and XMM0..5 (unchanged by this leaf).
        # Preserve guest stack bytes even when the output aliases a slot.
        return f"""    {{
        wrs64(R_rsp-8, {match[1]}ull);
        wrs64(R_rsp+8, R_rsi);
        wrs64(R_rsp-16, R_rdi);
        c->fn=0x160b0b6b0ull;
        const auto result=ori::gather3(R_rcx,R_rdx,R_r9);
        R_rax=result.last;
        R_rcx=result.offset;
        R_rdx=result.next;
        R_r10=result.end;
        R_r9=R_r11=0;
    }}"""
    parent=re.sub(r"(?m)^    PUSHL\((0x[0-9a-f]+)ull\); .*"+GATHER+r"\(c\);.*$",replace,parent)
    if sites!=["0x160b10075","0x160b10089","0x160b103a5","0x160b103c2"] or GATHER in parent:
        raise ValueError("Unexpected 426 gather sites")
    return '#include "managed/gather3.hpp"\nextern "C" '+parent.replace(CALLER,NATIVE)+'\n'


def wrapper():
    return f"""
#include "imports.h"
#include "managed/logic_trial.h"
extern void {BASE}(CPU *);
extern void {FAST}(CPU *);
extern void {NATIVE}(CPU *);
// Choose the complete pair once. Keep the prior 426 experiment available
// on the reference branch. Caller and leaf cannot switch cooperative tasks.
void {CALLER}(CPU *c) {{
    unsigned mask=ori_logic_active;
    if(__builtin_expect(mask&128u,0)) {{
        ++ori_pair_counts.calls;
        if(mask&64u)++ori_pair_counts.used;
    }}
    if(__builtin_expect(mask&64u,0)) {{
        if(mask&ORI_NATIVE_426) {{
            ori_pair_counts.ran=2;
            {NATIVE}(c);
            return;
        }}
        ori_pair_counts.ran=1;
        {FAST}(c);
    }} else {BASE}(c);
}}
"""


def build(obj):
    trial=mobile/"pair-rcpc.o"
    ref=mobile/"pair-base.o"
    gate=mobile/"pair-gate.o"
    native=mobile/"pair-native.o"
    out=mobile/"pair426.o"
    cc=[*FLAGS,"-O1",*opts[1:],"-I",SRC,"-I",source,"-x","c","-","-c"]
    subprocess.run([*cc,"-march=armv8-a+rcpc","-o",trial],input=code(),text=True,check=True,**low)
    subprocess.run([*cc,"-o",gate],input=wrapper(),text=True,check=True,**low)
    subprocess.run([*FLAGS,*opts,"-march=armv8-a+rcpc","-I",SRC,"-x","c++","-std=gnu++17",
                    "-fno-exceptions","-fno-rtti","-c","-","-o",native],
                   input=native_code(),text=True,check=True,**low)
    if exports(native)!=[NATIVE] or subprocess.check_output([BIN/"llvm-nm.exe","-u",native]).strip():
        raise ValueError("Native 426 not self contained")
    subprocess.run([BIN/"llvm-objcopy.exe","--redefine-sym",CALLER+"="+BASE,
                    "--rename-section",".text."+CALLER+"=.text."+BASE,obj,ref],check=True,**low)
    for old,new,expected in ((CALLER,FAST,161),("ori_logic_original",LEAF,6)):
        a=instructions(obj,old)
        b=instructions(trial,new)
        if not a or sum("ldapr" in l for l in b)!=expected or a!=[l.replace("ldapr","ldar") for l in b]:
            raise ValueError("Changes outside RCpc acquisition in "+old)
    subprocess.run([BIN/"ld.lld.exe","-r","-o",out,ref,trial,native,gate],check=True,**low)
    if exports(out)!=sorted(exports(obj)+[BASE,FAST,LEAF,NATIVE]):
        raise ValueError("Unexpected pair exports")
    reloc=subprocess.check_output([BIN/"llvm-objdump.exe","-r",out],text=True)
    for caller,target in ((BASE,GATHER),(FAST,LEAF)):
        part=reloc.split("RELOCATION RECORDS FOR [.text."+caller+"]:",1)[1].split("\n\n",1)[0]
        hits=re.findall(r"([0-9a-f]+)\s+R_AARCH64_CALL26\s+(\S+)",part)
        if [(int(k,16),t) for k,t in hits]!=[(x,target) for x in (0xecc,0xf94,0x1a0c,0x1af0)]:
            raise ValueError("Unexpected call targets in "+caller)
    print("Main pair verified: 167 RCpc loads, four calls per path")
    return out
