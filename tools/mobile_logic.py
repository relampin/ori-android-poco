"""Specialize two measured loops without changing guest loads, stores or CPU flags."""
import subprocess
from boot import FLAGS,SRC
from mobile_unity import source,mobile,digest,opts,exports,low
from mobile_jobs import modified

GATHER="F_160b0b6b0"
COPY="F_1608c3ca0"
LOOPS={
    330:(COPY,"L_1608c4101","R_rax","R_rcx","R_rdx",7),
    426:(GATHER,"L_160b0b6f0","R_r8","R_r10","R_rbx",3),
}


def original(unit):
    if unit==330:return modified()
    if unit!=426:raise ValueError("Unknown unit")
    path=source/"chunk_0426.c"
    if digest(path)!="f94251af49b6eefb9548dc489c8a9bb34fcd39faafafa36674f2dde213cdba36":
        raise ValueError("Recheck unit 426 source")
    if digest(mobile/"chunk_0426.o")!="bc851ab48a6b2424ac2984076a93ce780ef09582eae836714a50e3f61ac56c45":
        raise ValueError("Recheck unit 426 object")
    return path.read_text(encoding="utf8")


def loop(code,unit):
    symbol,label,*_=LOOPS[unit]
    begin=label+":;"
    end=f"if (!zf) goto {label};"
    fn=code.split("void "+symbol+"(CPU *c) {",1)[1].split("\n}",1)[0]
    if code.count(begin)!=1 or fn.count(end)!=1 or fn.count(label)!=2:
        raise ValueError("Unexpected control flow into loop")
    return fn[fn.index(begin):fn.index(end)+len(end)]


def unswitch(base,label,src,dst,mask):
    # All increments and offsets in these verified loops are multiples of
    # mask+1. The guard remains true across every trip, including aliasing.
    def branch(read,write):
        name=label+("_a" if read else "_u")+("a" if write else "u")
        assumptions="\n".join(
            f"    __builtin_assume(({reg} & {mask}u) {'==' if aligned else '!='} 0);"
            for reg,aligned in ((src,read),(dst,write)))
        return base.replace(label,name).replace(name+":;",name+":;\n"+assumptions)
    return f"""        if (({src} & {mask}u)==0) {{
            if (({dst} & {mask}u)==0) {{
{branch(True,True)}
            }} else {{
{branch(True,False)}
            }}
        }} else {{
            if (({dst} & {mask}u)==0) {{
{branch(False,True)}
            }} else {{
{branch(False,False)}
            }}
        }}"""


def specialize(code,unit):
    _,label,src,dst,count,mask=LOOPS[unit]
    base=loop(code,unit)
    hot=unswitch(base,label,src,dst,mask)
    header='#include "managed/logic_trial.h"\n'
    if unit==330:
        prefix=f"""    if (ori_logic_use(330,{count})) {{
{hot}
    }} else {{
{base}
    }}"""
        return header+code.replace(base,prefix)
    # Keep the reference body and its four callers. The original computes
    # signed comparisons from flags, then discards those flags. Replace only
    # these two decisions in the candidate. R_r11 is sign extended from i32.
    definition="void "+GATHER+"(CPU *c) {"
    begin=code.index(definition)
    fn=code[begin:code.index("\n}",begin)+2]
    def local(name):
        return fn.replace(definition,"static __attribute__((noinline)) void "+name+"(CPU *c) {")
    candidate=local("ori_logic_gather").replace(base,hot)
    candidate=candidate.replace("if ((sf!=of)) goto L_160b0b724;","if ((int64_t)R_r11<4) goto L_160b0b724;")
    candidate=candidate.replace("if ((sf==of)) goto L_160b0b757;","if ((int64_t)R_r9>=(int64_t)R_r11) goto L_160b0b757;")
    # The residual zero to three items also dominate some short calls.
    tail="L_160b0b73a"
    start=candidate.index(tail+":;")
    finish="if (!zf) goto "+tail+";"
    short=candidate[start:candidate.index(finish,start)+len(finish)]
    candidate=candidate.replace(short,unswitch(short,tail,"R_rdx","R_r10",3))
    wrapper="__attribute__((noinline)) "+definition+"""
    int32_t n=(int32_t)c->r8;
    if(ori_logic_use(426,n>0?(uint32_t)n:0))ori_logic_gather(c);
    else ori_logic_original(c);
}"""
    return header+code.replace(fn,"\n".join([local("ori_logic_original"),candidate,wrapper]))


def build(unit):
    name=f"chunk_{unit:04}.o"
    target=mobile/f"logic{unit}.o"
    subprocess.run([*FLAGS,"-O1",*opts[1:],"-I",SRC,"-I",source,"-c","-x","c","-","-o",target],
                   input=specialize(original(unit),unit),text=True,check=True,**low)
    if exports(mobile/name)!=exports(target):
        raise ValueError(f"Unit {unit} exports changed")
    if unit==426:
        from mobile_rcpc import instructions
        for old,new in ((GATHER,"ori_logic_original"),("F_160b0fb50","F_160b0fb50")):
            before=instructions(mobile/name,old)
            if not before or before!=instructions(target,new):
                raise ValueError("Reference or caller changed in 426")
    return target


if __name__=="__main__":
    for unit in LOOPS:print(build(unit))
