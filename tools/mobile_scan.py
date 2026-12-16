"""Batch private array reads in the verified main-task SIMD scan."""
import subprocess
from boot import BIN,FLAGS,SRC
from mobile_rcpc import instructions
from mobile_unity import mobile,source,low,digest,opts,exports

NAME="F_160896510"
BASE="ori_scan_base"
FAST="ori_scan_batched"
UNIT="chunk_0323.o"


def candidate():
    src=source/"chunk_0323.c"
    if (digest(src)!="1011ccef60f11887bfd766383f5c5eca96c6137271d82f48e1a51a6c84d3855e" or
        digest(mobile/UNIT)!="fde68a055bb03a0baa3eface0208014ae197bc5f37f96512865d169a53e7cb16"):
        raise ValueError("Recheck unit 323")
    text=src.read_text(encoding="utf8")
    start=text.index("void "+NAME+"(CPU *c) {")
    body=text[start:text.index("\n}",start)+2].replace(NAME,FAST).splitlines()
    if text.count(NAME)!=2 or body[30]!="L_1608965a0:;":
        raise ValueError("Recheck scan callers or loop")
    # Each iteration reads all 128 bytes unconditionally. The intervening
    # guest stack writes cannot overlap this array because of the gate below.
    for index,register,slot in [(31,1,1),(33,0,0),(34,10,2),(35,8,3),
                                (36,6,4),(37,4,5),(44,2,7),(79,3,6)]:
        offset=f" + 0x{slot*16:x}ull" if slot else ""
        if body[index].strip()!=f"X_{register} = rdx((uint64_t)(R_rax{offset}));":
            raise ValueError("Unexpected scan read")
        body[index]=f"    X_{register} = batch[{slot}];"
    body.insert(31,"""    __builtin_memcpy(batch,(const void *)(uintptr_t)R_rax,sizeof(batch));
    __atomic_thread_fence(__ATOMIC_ACQUIRE);""")
    body.insert(1,"    XMM batch[8];")
    return '#include "imports.h"\n__attribute__((noinline)) '+"\n".join(body)+"\n"


def selector():
    return f"""
#include "imports.h"
#include "managed/logic_trial.h"
#include "managed/scheduler.h"
extern void {BASE}(CPU *);
extern void {FAST}(CPU *);

static inline int local_scan(const CPU *c){{
    uint32_t items=(uint32_t)c->r8,index=(uint32_t)c->rdx;
    if(items<32 || items>65536 || index>INT32_MAX || c->rsp<216)return 0;
    uint64_t offset=(uint64_t)index*4,bytes=(uint64_t)items*4;
    if(!c->rcx || c->rcx>UINTPTR_MAX-offset)return 0;
    uint64_t start=c->rcx+offset;
    if(start>UINTPTR_MAX-bytes || (start<c->rsp && c->rsp-216<start+bytes))return 0;
    return ori_guest_range(start,bytes,0);
}}
void {NAME}(CPU *c){{
    unsigned mask=ori_logic_active;
    if(__builtin_expect((mask&768u)!=0,0)){{
        unsigned ok=local_scan(c);
        if(mask&512u){{
            ++ori_scan_counts.calls;
            ori_scan_counts.eligible+=ok;
        }}
        if(ok && (mask&256u)){{
            ori_scan_counts.ran=1;
            {FAST}(c);
            return;
        }}
    }}
    {BASE}(c);
}}
"""


def build():
    gate,ref,alt,out=[mobile/("scan-"+k+".o") for k in ("gate","ref","alt","323")]
    for obj,code in ((alt,candidate()),(gate,selector())):
        subprocess.run([*FLAGS,*opts,"-I",SRC,"-I",source,"-c","-x","c","-","-o",obj],
                       input=code,text=True,check=True,**low)
    subprocess.run([BIN/"llvm-objcopy.exe","--redefine-sym",NAME+"="+BASE,
                    "--rename-section",".text."+NAME+"=.text."+BASE,mobile/UNIT,ref],check=True,**low)
    if instructions(ref,BASE)!=instructions(mobile/UNIT,NAME):
        raise ValueError("Original scan changed")
    subprocess.run([BIN/"ld.lld.exe","-r","-o",out,ref,alt,gate],check=True,**low)
    if exports(out)!=sorted(exports(mobile/UNIT)+[BASE,FAST]):
        raise ValueError("Scan exports changed")
    return out
