"""Cross-check cooperative CPU accounting and mobile linkage without an APK."""
from pathlib import Path
import subprocess
import tempfile

import lief
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_PC, UC_ARM64_REG_LR, UC_ARM64_REG_SP, UC_ARM64_REG_X0
from build import BIN, CC, OUT, ROOT

FIXTURE = r"""
#include "managed/worker_cost.h"
#include <stddef.h>
void *memset(void *p,int c,size_t n){
    volatile unsigned char *s=p;
    while(n--)*s++=c;
    return p;
}
static WorkerCost meter;
static uint64_t now,total;
static unsigned calls,reports,err,frame_end,count,switches;
static WorkerCostRow result[3];
static uint64_t clock_ticks(void){++calls;return now;}
static void emit(unsigned frame,const WorkerCost *m){
    ++reports;
    frame_end=frame;
    err=m->error;
    total=m->previous-m->start;
    count=m->count;
    switches=m->switches;
    for(unsigned i=0;i<count && i<3;i++)result[i]=m->rows[i];
    now+=500; // Reporting overhead must be excluded.
}
static void frame(unsigned f,int level,unsigned color,unsigned id,unsigned tid){
    worker_cost_frame(&meter,f,level,color,id,tid,clock_ticks,emit);
}
static void play(unsigned from,unsigned to,unsigned id,unsigned tid){
    for(unsigned f=from;f<=to;f++)frame(f,299,f-f%100,id,tid);
}
static void handoff(unsigned id,unsigned tid){
    worker_cost_switch(&meter,id,tid,clock_ticks);
}
static int check_mark(void){
    WorkerCost m={.active=1,.start=100,.previous=100,.last=120};
    WorkerMark prev={0};
    WorkerSlice bad=worker_slice(&m,&prev,120,11,101);
    if(bad.valid)return 16; // discontinuous frame
    worker_cost_charge(&m,0,1,155,1);
    worker_cost_charge(&m,3,77,165,1);
    WorkerSlice a=worker_slice(&m,&prev,121,11,191);
    if(!a.valid || a.logic!=55 || a.render!=26 || a.other!=10)return 17;
    if(m.previous!=165 || m.count!=2 || m.rows[0].ticks!=55)return 18;
    m.last++;
    worker_cost_charge(&m,11,6,200,1);
    worker_cost_charge(&m,0,2,270,1);
    WorkerSlice b=worker_slice(&m,&prev,122,11,280);
    if(!b.valid || b.logic!=70 || b.render!=19 || b.other!=0)return 19;
    m.last++;
    if(worker_slice(&m,&prev,123,11,269).valid)return 20;
    m.last++;
    if(worker_slice(&m,&prev,124,11,300).valid)return 21; // no previous
    m.last++;m.error=1;
    if(worker_slice(&m,&prev,125,11,320).valid)return 22;
    m=(WorkerCost){.active=1,.start=400,.previous=400,.last=240};
    WorkerSlice c=worker_slice(&m,&prev,241,0,408);
    if(!c.valid || c.logic!=8 || c.render || c.other)return 23;
    m.active=0;m.last++;
    if(worker_slice(&m,&prev,242,0,410).valid)return 24;
    return 0;
}
int test(uint64_t tick){
    int mark=check_mark();
    if(mark)return mark;
    now=tick;
    frame(120,298,120,0,100);
    frame(240,299,238,0,100); // Color from previous scene
    frame(360,299,361,0,100); // Future sample
    handoff(0,100);
    if(calls || reports)return 1;
    play(361,480,0,100);
    if(calls!=1 || reports)return 2;
    now+=70;handoff(0,100);
    play(481,540,40,101);
    now+=40;handoff(40,101);
    now+=60;handoff(0,100);
    now+=80;play(541,600,40,102); // Reused slot with a new virtual thread
    if(calls!=6 || reports!=1 || frame_end!=600 || err || count!=3 || switches!=3 || total!=250)return 3;
    if(result[0].id || result[0].tid!=100 || result[0].ticks!=130 ||
       result[0].switches!=2 || result[0].presents)return 4;
    if(result[1].id!=40 || result[1].tid!=101 || result[1].ticks!=40 ||
       result[1].switches!=1 || result[1].presents!=60)return 5;
    if(result[2].id!=40 || result[2].tid!=102 || result[2].ticks!=80 ||
       result[2].switches || result[2].presents!=60)return 6;
    now+=90;play(601,720,40,102);
    if(calls!=8 || reports!=2 || err || count!=1 || switches || total!=90 ||
       result[0].ticks!=90 || result[0].presents!=120)return 7;
    now=0;handoff(40,102);
    now=tick+5000;play(721,840,0,100);
    if(reports!=3 || err!=1 || switches!=1)return 8;
    now--;play(841,960,0,100);
    if(reports!=4 || err!=1)return 9;
    now+=25;play(961,1080,0,100);
    if(reports!=5 || err || total!=25)return 10;
    frame(1081,299,960,0,100); // Too old
    if(meter.active)return 11;
    play(1082,1200,0,100);
    frame(1201,299,0,0,100); // Color lost
    if(meter.active)return 12;
    play(1202,1320,0,100);
    frame(1321,298,1320,0,100);
    if(meter.active)return 13;
    play(1322,1440,0,100);
    play(1442,1560,0,100); // Discontinuous frame numbers
    if(reports!=5 || !meter.active)return 14;
    for(unsigned i=0;i<=WORKER_ROWS;i++)handoff(1,i+200);
    play(1561,1680,0,100);
    if(reports!=6 || err!=2 || count!=WORKER_ROWS)return 15;
    return 0;
}
"""


def check_link(src, tmp):
    includes = ["-I", OUT/"dx-android/gen", "-I", OUT/"coverage/unity", "-I", OUT/"managed/apk"]
    base = [*CC, "-DLOAD_UNITY", *includes, "-Werror=format"]
    boot = [*base, "-mno-outline-atomics", "-ffreestanding", "-fno-stack-protector", "-DPOCO_SCENE"]
    surface = [*base, "-DMANAGED_EH"]
    subprocess.run([*boot, "-fsyntax-only", src/"boot.c"], check=True)
    subprocess.run([*surface, "-fsyntax-only", src/"managed/surface.c"], check=True)
    subprocess.run([*boot, "-DAK_OFFLINE", "-c", src/"boot.c", "-o", tmp/"module.o"], check=True)
    subprocess.run([*surface, "-DORI_RCPC_TRIAL", "-c", src/"managed/surface.c",
                    "-o", tmp/"surface.o"], check=True)
    subprocess.run([BIN/"ld.lld.exe", "-r", tmp/"module.o", tmp/"surface.o",
                    "-o", tmp/"combined.o"], check=True)
    for name, kind in (("surface", "U"), ("combined", "T")):
        symbols = subprocess.check_output([BIN/"llvm-nm.exe", tmp/(name+".o")], text=True)
        for sym in ("ori_worker_frame","ori_worker_slice"):
            assert any(s.split()[-2:] == [kind, sym] for s in symbols.splitlines()), name


def main():
    src = ROOT/"android"
    with tempfile.TemporaryDirectory() as temp:
        check_link(src, Path(temp))
        binary = Path(temp)/"worker-cost"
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
        cpu.emu_start(image.entrypoint, stop, count=300000)
        assert cpu.reg_read(UC_ARM64_REG_PC) == stop
        code = cpu.reg_read(UC_ARM64_REG_X0)
        assert code == 0, f"ARM64 worker fixture failed check {code}"
    print("ARM64 worker costs, generation reuse, clock recovery, scene gates and mobile linkage passed")


if __name__ == "__main__":
    main()
