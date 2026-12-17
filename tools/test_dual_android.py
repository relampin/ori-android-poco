"""Run the real ARM64 cooperative handoff, with a synchronized mock of one native Draw."""
import argparse
import json
import subprocess
from boot import SRC, CC, OUT
from poco_native_jobs import execute

FIXTURE=r"""
#define _GNU_SOURCE
#include <assert.h>
#include <unistd.h>
#include <stdatomic.h>
#include <stdio.h>
#include <sched.h>
#define ready job_ready
#include "managed/dual.c"
#undef ready
#define ORI_DUAL_TRIAL
#define MAX_WORKERS 11
#define EVENT_LIMIT 4
#define BAD_STATE 1
#define boot_stop(...) abort()
typedef struct {uint64_t fn;} CPU;

typedef struct {unsigned live,mutex,depth,owner,signaled;} BootEvent;
static BootEvent events[4];
#include "guest_local.h"
static unsigned graphics_presents,graphics_shaders,scene_total_read;
static struct {unsigned count;} wave;
static unsigned sound_notifying;
static unsigned rd32(uint64_t a){abort();}
static uint64_t host_ticks(void){return ns();}
static uint64_t thread_clock_100ns(void){return ns()/100;}
static void host_delay(uint64_t n){abort();}
static void sound_pump(CPU *p,int i){abort();}
static _Atomic unsigned arrived,ack,finished;
static uint32_t error_dx(unsigned k,unsigned s,void *ctx,const uint64_t *a,void **o){
    assert(gettid()!=getpid());
    return 0x80004005u;
}
static int main_tid,context;
static uint32_t native_dx(unsigned k,unsigned s,void *ctx,const uint64_t *a,void **o){
    assert(gettid()!=main_tid && k==5 && s==12 && ctx==&context && !o);
    assert(!a[0] && a[2]==9 && a[3]==(uint32_t)-1 && !a[4] && !a[5]);
    unsigned v=a[1];
    atomic_store(&arrived,v);
    while(atomic_load(&ack)!=v)sched_yield();
    atomic_store(&finished,v);
    return 0;
}
@workers@
static _Alignas(16) unsigned char alternate[1<<18];
static unsigned total,overlap;
static void render(void){
    assert(active_worker==11 && guest_local.tid==111 && !guest_local.last_error && !guest_local.tls[9]);
    guest_local.last_error=912;guest_local.tls[9]=71;
    unsigned n=0;
    for(unsigned f=1;f<=600;f++){
        graphics_presents=f;
        if(f==360 || f==480){total+=submitted;overlap+=overlaps;}
        ori_dual_frame(f,299,f,1);
        if(f<120 || f==600){assert(!dual_mode);continue;}
        unsigned expected=(f>=240 && f<480)?2:1;
        assert(dual_mode==expected);
        unsigned hr=42;
        uint64_t args[6]={UINT64_MAX,n+1,9,UINT64_MAX,99,88};
        CPU *c=&workers[11].cpu;
        assert(!dual_draw(c,5,12,&context,args,&hr)); // peer still blocked
        events[0].signaled=1;
        dual_signal(1);
        assert(dual_peer_ready());
        int taken=dual_draw(c,5,12,&context,args,&hr);
        assert(taken==(expected==2));
        if(taken){
            n++;
            assert(!hr && atomic_load(&finished)==n && !issued);
            assert(!dual_draw(c,5,12,&context,args,&hr));
        }else{
            assert(hr==42 && schedule_worker(c,0));
        }
        assert(active_worker==11 && guest_local.tid==111 && guest_local.last_error==912 && guest_local.tls[9]==71);
        assert(!events[0].signaled);
    }
    assert(n==240 && !dual_mode);
    events[0].signaled=1;
    workers[11].finished=1;
    schedule_worker(&workers[11].cpu,0);
    abort();
}
int main(void){
    alarm(15);
    main_tid=gettid();
    assert(!setenv("ORI_DUAL_TRIAL","1",1));
    assert(!dual_scalar(5,14) && !dual_scalar(5,15) && !dual_scalar(10,8));
    assert(!dual_scalar(7,39) && !dual_scalar(4,12));
    assert(dual_scalar(7,20) && dual_scalar(5,21) && dual_scalar(5,13));
    worker_count=11;
    for(unsigned k=1;k<11;k++)workers[k].suspended=1;
    guest_init_slot(11,111);
    workers[11].tid=111;
    workers[11].saved[11]=(uintptr_t)render;
    workers[11].saved[20]=(uintptr_t)alternate+sizeof alternate;
    events[0].live=1;
    workers[0].tid=100;
    guest_init_slot(0,100);
    guest_local.last_error=713;guest_local.tls[9]=33;
    unsigned n=0,runs=0;
    while(!workers[11].finished){
        workers[0].wait=1;workers[0].wait_until=UINT64_MAX;
        assert(schedule_worker(&workers[0].cpu,0));
        workers[0].wait=0;
        assert(active_worker==0 && guest_local.tid==100 && guest_local.last_error==713 && guest_local.tls[9]==33);
        assert(events[0].signaled);
        events[0].signaled=0;
        if(dual_mode==2){
            ++n;
            assert(issued);
            while(atomic_load(&arrived)!=n)sched_yield();
            atomic_store(&ack,n);
            if(n%2)dual_fence(); // next graphics call, otherwise fence at switch
        }
        ++runs;
    }
    assert(runs==481 && n==240 && total==240 && overlap==240);
    dual_stop();
    for(unsigned i=1;i<=240;i++)dual_frame(i,299,i,1,11,111);
    assert(dual_mode==2);
    dual_frame(241,298,241,1,11,111);
    assert(!dual_mode);
    dual_stop();
    dual_frame(120,299,120,0,11,111);
    assert(!dual_mode);
    dual_frame(240,299,239,1,11,111);
    assert(!dual_mode);
    dual_frame(360,299,360,1,11,111);
    assert(dual_mode==1);
    dual_frame(361,299,361,1,11,112);
    assert(!dual_mode);
    dual_stop();
    for(unsigned i=1;i<=240;i++)dual_frame(i,299,i,1,11,111);
    DualDraw err={.kind=5,.slot=14,.context=&context};
    assert(!dual_submit(&err,error_dx));
    err.slot=13;
    assert(dual_submit(&err,error_dx));
    assert(!dual_submit(&err,error_dx));
    assert(dual_result()==0x80004005u && !dual_submit(&err,error_dx));
    dual_frame(241,299,241,1,11,111);
    assert(!dual_mode);
    dual_stop();
    for(unsigned i=1;i<=240;i++)dual_frame(i,299,i,1,11,111);
    assert(dual_submit(&err,error_dx));
    dual_stop(); // release must join even with a pending draw
    assert(!issued && !pending && !started && !dual_mode);
    printf("mock draws=%u overlapping=%u main_resumes=%u TLS=ok cancellation=ok failed_draw=ok shutdown=ok\n",total,overlap,runs);
}
"""


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--device",action="store_true")
    args=p.parse_args()
    workers=(SRC/"workers.h").read_text(encoding="utf8")
    workers=workers.split("static int schedule(CPU *c)",1)[0].replace('#include "audio_out.h"',"").replace("#pragma once","")
    source=FIXTURE.replace("@workers@",workers)
    binary=OUT/"boot/test-dual"
    binary.parent.mkdir(exist_ok=True,parents=True)
    subprocess.run([*CC,"-I",SRC,"-Werror=format","-fno-strict-aliasing","-fno-stack-protector",
                    "-x","c","-","-llog","-o",binary],input=source,text=True,check=True)
    if args.device:
        out,report,tag=execute(binary)
        if "mock draws=240 overlapping=240 main_resumes=481 TLS=ok cancellation=ok failed_draw=ok shutdown=ok" not in out:
            raise ValueError(out)
        dest=OUT/"managed/device-runs"/("dual-mock-"+tag+".json")
        dest.parent.mkdir(exist_ok=True,parents=True)
        report["mock"]=out
        dest.write_text(json.dumps(report,indent=2),encoding="utf8")
        print(dest)
        print(out)


if __name__=="__main__":main()
