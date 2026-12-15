"""Opt-in synchronous jobs at the verified unit 330 loop. Preserve baseline objects."""
import subprocess
from boot import FLAGS,SRC
from mobile_unity import digest,source,mobile,opts,exports,low

UNIT="chunk_0330.o"
ENTRY="    R_rdx = (uint32_t)((uint32_t)R_r8);\nL_1608c4101:;"
PREFIX="""    R_rdx = (uint32_t)((uint32_t)R_r8);
    if (__builtin_expect(ori_copy_mode!=0,0) && ori_copy_prefix(R_rax,R_rcx,R_rdx)) {
        uint64_t advance = (R_rdx-1u)*16u;
        R_rax+=advance;
        R_rcx+=advance;
        R_rdx=1;
    }
L_1608c4101:;"""


def modified():
    file=source/"chunk_0330.c"
    if digest(file)!="7374c09cd069b84364a764d5f66cf9b0f296b7dcf0175658cc838253453a9e2f":
        raise ValueError("Recheck source of the 16-byte loop")
    if digest(mobile/UNIT)!="eac940335d42ebb3cd2375292fa6c07f7e2bc85c88051c9710ce09c3ee4b2c01":
        raise ValueError("Recheck ARM64 object of the 16-byte loop")
    code=file.read_text(encoding="utf8")
    if code.count(ENTRY)!=1:raise ValueError("Ambiguous loop site")
    return '#include "managed/scheduler.h"\n'+code.replace(ENTRY,PREFIX)


def build():
    target=mobile/"jobs330.o"
    subprocess.run([*FLAGS,"-O1",*opts[1:],"-I",SRC,"-I",source,"-c","-x","c","-","-o",target],
                   input=modified(),text=True,check=True,**low)
    if exports(mobile/UNIT)!=exports(target):
        raise ValueError("Unit 330 exports changed")
    return target


if __name__=="__main__":build()
