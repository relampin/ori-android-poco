"""Opt-in comparison of one Unity acquire-load loop. Do not change the base objects."""
import hashlib
import re
import subprocess
from boot import BIN,FLAGS,SRC
from hot_unity import opts
from mobile_unity import source,mobile,low,digest

UNIT="chunk_0610.o"
NAME="F_1611caa80"
UNIT_SHA="5c8c4ad8e13dfbd8d9fd12f3ac9b8c039dd68cd7ade83844360ebb63cd30dba5"
OBJ_SHA="0f12b84ef521e0b22a9ebebeb47e3512b618727ac7153c1c6ae8baf787147ca5"


def fragment():
    path=source/"chunk_0610.c"
    if digest(path)!=UNIT_SHA:raise ValueError("Different Unity source")
    src=path.read_text(encoding="utf8")
    start=src.index(f"void {NAME}(CPU *c) {{")
    body=src[start:src.index("\n}",start)]
    if hashlib.sha256(body.encode()).hexdigest()!="d1a5f801c54a6c856221177b738131901c6083975e5237a9c6e4977844822880":
        raise ValueError("Unexpected copy function")
    return body+"\n}\n"


def prepared():
    """Keep the verified RCpc entry, terminal iteration and tail intact."""
    lines=fragment().replace(NAME,"ori_prep_copy").splitlines()
    if len(lines)!=306 or "rd64(0x161561788ull)" not in lines[164]:
        raise ValueError("Unexpected forward copy branch")
    # Check the threshold before adjusting the iteration counter. Both
    # branches implement the same final 128 bytes and guest register writes.
    for i in (222,170):
        if not lines[i].endswith(":;") or "X_0 = rdx" not in lines[i+1]:
            raise ValueError("Unexpected block loop")
    # Take the original threshold branch once. Its loop back-edges jump to
    # the store labels, so these preheaders cannot go on the inner labels.
    lines[165:167]=["""    {
        unsigned use_low = cf || zf;
        uint64_t prefix = ori_prep_prefix(R_r10,R_r11,R_rcx,R_r8,R_r9);
        if(prefix){R_rcx+=prefix;R_r9=1;}
        if(use_low)goto L_1611cacc8;
        goto L_1611cad88;
    }"""]
    return "\n".join(lines)+"\n"


def instructions(obj,symbol):
    data=subprocess.check_output([BIN/"llvm-objdump.exe","-d","--no-show-raw-insn",
                                  "--disassemble-symbols="+symbol,obj],text=True)
    return [s.replace(symbol,NAME) for s in data.splitlines() if re.match(r"^\s*[0-9a-f]+:",s)]


def build_prepared():
    output=mobile/"rcpc-prep.o"
    text='#include "imports.h"\n#include "managed/prep_copy.h"\n'+prepared()
    subprocess.run([*FLAGS,*opts,"-march=armv8-a+rcpc","-I",SRC,"-I",source,
                    "-c","-x","c","-","-o",output],input=text,text=True,check=True,**low)
    if not instructions(output,"ori_prep_copy"):
        raise ValueError("Missing preparation routine")
    return output


def build():
    # Only other units call this symbol. Rename the definition in its own
    # object, so all original table entries and callers still use the wrapper.
    if digest(mobile/UNIT)!=OBJ_SHA:raise ValueError("Unexpected Unity object")
    ref=mobile/"rcpc-original.o"
    variant=mobile/"rcpc-variant.o"
    source_text='#include "imports.h"'+"\n"+fragment().replace(NAME,"ori_rcpc_copy")
    subprocess.run([BIN/"llvm-objcopy.exe","--redefine-sym",NAME+"=ori_standard_copy",
                    mobile/UNIT,ref],check=True,**low)
    subprocess.run([*FLAGS,*opts,"-march=armv8-a+rcpc","-I",SRC,"-I",source,
                    "-c","-x","c","-","-o",variant],input=source_text,text=True,check=True,**low)
    original=instructions(ref,"ori_standard_copy")
    trial=instructions(variant,"ori_rcpc_copy")
    if len(original)<1000 or original!=[line.replace("ldapr","ldar") for line in trial]:
        raise ValueError("Control flow, registers, barriers or other instructions differ")
    count=sum("ldapr" in line for line in trial)
    if count!=119:raise ValueError("Unexpected acquire count")
    print("Alternative verified",len(original),"instructions,",count,"acquires changed")
    return ref,variant


if __name__=="__main__":build()
