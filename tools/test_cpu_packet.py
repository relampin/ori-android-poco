"""Round-trip maximum-width CPU packets through the POCO logger without opening a game."""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path
from uuid import uuid4

from build import CC, ROOT, OUT
from poco_cpu import parse

FIXTURE = r"""
#include <signal.h>
#include <pthread.h>
#include <errno.h>
static uintptr_t stall_base=0x4000000, stall_limit=0xffffffff;
static pthread_t stall_thread;
#include "managed/cpu_samples.h"
_Atomic unsigned long long ori_cpu_owner;
int main(void){
    stall_thread=pthread_self();
    sample_live=1;
    sample_first_frame=61;
    __android_log_print(ANDROID_LOG_INFO,"OriPerf","CpuTimer tid=%d enabled=1 error=0",gettid());
    for(unsigned i=0;i<97;i++){
        publish_cpu_owner(i%2 ? 11 : 0,0xffffffffu-i);
        cpu_record_pc(stall_base+0x80000000u+i);
    }
    cpu_samples_frame(90);
    printf("%d\n",getpid());
    return 0;
}
"""


def run(binary):
    from phone_test import device
    phone,info=device()
    if info["model"]!="2311DRK48I" or phone("shell","pidof com.poiopro.orinative || true"):
        raise SystemExit("Requires an idle POCO with the port closed")
    folder="/data/local/tmp/ori-packet-"+uuid4().hex
    remote=folder+"/packet"
    phone("shell","mkdir",folder)
    try:
        phone("push",binary,remote)
        phone("shell","chmod","700",remote)
        pid=int(phone("shell",remote))
        log=phone("logcat","-d","--pid="+str(pid),"-s","OriPerf:I")
    finally:
        phone("shell","rm","-f",remote)
        phone("shell","rmdir",folder)
    owners=[]
    values,windows,lost=parse(log,pid,61,90,owners=owners)
    if (lost or windows!=[(61,90)] or values!=[0x80000000+i for i in range(97)]
            or owners!=[f"{11 if i%2 else 0}/{0xffffffff-i}" for i in range(97)]):
        raise ValueError("Truncated or misassigned CPU samples")
    widths=[len(s.split("CpuOwners ",1)[1].split("ids=",1)[1].strip().split(","))-1
            for s in log.splitlines() if "CpuOwners " in s]
    if widths!=[48,48,1]:
        raise ValueError("Unexpected packet sizes")
    print(json.dumps(dict(model=info["model"],pid=pid,packets=widths,samples=len(values),lost=lost)))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--device",action="store_true")
    args=p.parse_args()
    with tempfile.TemporaryDirectory(dir=OUT/"boot") as temp:
        binary=Path(temp)/"packet"
        subprocess.run([*CC,"-I",ROOT/"android","-Werror=format","-x","c","-","-llog","-o",binary],
                       input=FIXTURE,text=True,check=True)
        if args.device:run(binary)
