"""Exercise CPU cost accounting in an isolated ARM64 fixture without game inputs."""
from pathlib import Path
import subprocess
import tempfile

import lief
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_PC, UC_ARM64_REG_LR, UC_ARM64_REG_SP, UC_ARM64_REG_X0
from build import CC, OUT, ROOT

FIXTURE = r"""
#include "managed/cpu_cost.h"
#include <signal.h>
#include <pthread.h>
#include <errno.h>
static uintptr_t stall_base=0x4000000,stall_limit=4096;
static pthread_t stall_thread;
#include "managed/cpu_samples.h"
_Atomic unsigned long long ori_cpu_owner;
int test(uint64_t tick){
    publish_cpu_owner(0,3922);
    cpu_record_pc(stall_base+4);
    publish_cpu_owner(11,3933);
    cpu_record_pc(stall_base+stall_limit);
    publish_cpu_owner(11,4029);
    cpu_record_pc(stall_base+12);
    if(sample_count!=3 || sample_pc[0]!=4 || sample_pc[1] || sample_pc[2]!=12)return 100;
    if(sample_owner[0]!=((uint64_t)3922<<32) ||
       sample_owner[1]!=(((uint64_t)3933<<32)|11) ||
       sample_owner[2]!=(((uint64_t)4029<<32)|11))return 101;
    sample_count=ORI_CPU_SLOTS;
    cpu_record_pc(stall_base+100);
    if(sample_count!=ORI_CPU_SLOTS+1 || sample_pc[0]!=4 || sample_owner[0]!=((uint64_t)3922<<32))return 102;
    CpuCost c={0}, out={0};
    ThrowStart t={tick,2,1};
    cost_resume(&c,&t,tick+240,2,1);
    cost_resume(&c,&t,tick+250,2,1); // Already consumed
    t=(ThrowStart){tick,2,1};
    cost_resume(&c,&t,tick+500,3,1); // Different worker
    t=(ThrowStart){tick,3,1};
    cost_resume(&c,&t,tick+500,3,2); // New frame
    t=(ThrowStart){tick,3,2};
    cost_resume(&c,&t,tick-1,3,2); // Regressing clock
    t=(ThrowStart){0,3,2};
    cost_resume(&c,&t,tick+800,3,2); // No start timestamp
    cost_sleep(&c,5000000,tick,tick+5020000,0);
    cost_sleep(&c,1000000,tick,tick+80000,-1);
    for(unsigned f=0;f<120;f++)if(cost_window(&c,f,&out))return 1;
    if(!cost_window(&c,120,&out))return 2;
    if(out.measured!=1 || out.skipped!=5 || out.eh_ticks!=240)return 3;
    if(out.sleeps!=2 || out.interrupted!=1 || out.requested_ns!=6000000 || out.sleep_ns!=5100000)return 4;
    if(!cost_window(&c,240,&out) || out.measured || out.skipped || out.sleeps ||
       out.interrupted || out.eh_ticks || out.requested_ns || out.sleep_ns)return 5;
    return 0;
}
"""

def main():
    src = ROOT/"android"
    for mode in ([], ["-DMANAGED_EH"]):
        subprocess.run([*CC, "-DLOAD_UNITY", *mode, "-I", OUT/"coverage/unity",
                        "-I", OUT/"managed/apk", "-fsyntax-only", "-Werror=format",
                        src/"host.c"], check=True)
    with tempfile.TemporaryDirectory() as temp:
        binary = Path(temp)/"cpu-cost"
        subprocess.run([*CC, "-I", src, "-static", "-nostdlib", "-ffreestanding",
                        "-fno-stack-protector", "-Wl,-e,test,--image-base=0x4000000",
                        "-x", "c", "-", "-o", binary], input=FIXTURE, text=True, check=True)
        image = lief.parse(str(binary))
        cpu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        cpu.mem_map(0x4000000, 0x100000)
        for seg in image.segments:
            if seg.type == lief.ELF.Segment.TYPE.LOAD:
                cpu.mem_write(seg.virtual_address, bytes(seg.content))
        stop = 0x40ff000
        cpu.reg_write(UC_ARM64_REG_SP, stop-4096)
        cpu.reg_write(UC_ARM64_REG_LR, stop)
        cpu.reg_write(UC_ARM64_REG_X0, 1 << 40)
        cpu.emu_start(image.entrypoint, stop, count=10000)
        assert cpu.reg_read(UC_ARM64_REG_PC) == stop
        assert cpu.reg_read(UC_ARM64_REG_X0) == 0
    print("ARM64 owner tags, recycled workers, CPU cost windows, skipped catches, interrupted sleeps and host variants passed")

if __name__ == "__main__":
    main()
