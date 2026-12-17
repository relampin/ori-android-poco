// Two execution paths share the scheduler. The only mocked operation is DX.
// The forced rendezvous proves the command worker can run while 0 is active.
// Counts and timestamps from this fixture must never be used for game FPS.
#define _GNU_SOURCE
#ifdef NDEBUG
#undef NDEBUG
#endif
#include <assert.h>
#include <stdatomic.h>
#include <stdio.h>
#ifndef SPLIT_HOST_TEST
#include <unistd.h>
#endif
#include "managed/split.c"
#define ORI_SPLIT_TRIAL
#define MAX_WORKERS 11
#define EVENT_LIMIT 4
#define BAD_STATE 1
#define boot_stop(...) abort()
typedef struct {uint64_t fn;} CPU;
static struct {CPU cpu;} state;
typedef struct {unsigned live,mutex,depth,owner,signaled;} BootEvent;
static BootEvent events[4];
#include "guest_local.h"
static unsigned graphics_presents,graphics_shaders,scene_total_read;
static struct {unsigned count;} wave;
static unsigned sound_notifying;
static unsigned rd32(uint64_t a){(void)a;abort();}
static uint64_t host_ticks(void){return stamp(CLOCK_MONOTONIC);}
static void host_delay(uint64_t n){(void)n;abort();}
static void sound_pump(CPU *p,int i){(void)p;(void)i;abort();}
@workers@
#include "dx_methods.inc"
static int ctx;
// Match the actual bridge's COM masks and array layouts on both contexts.
static void check_packets(void){
    unsigned tested=0;
    for(unsigned kind=5;kind<=7;kind+=2){
        for(unsigned slot=0;slot<160;slot++){
            if(!split_supported(kind,slot))continue;
            const DxMethod *m=&dx_method[kind][slot];
            assert(m->name && !m->output && !m->xmm && m->argc<=5);
            uint64_t a[6]={UINT64_MAX,1,2,3,4,5},refs[]={0x123456789abcULL,0};
            uint32_t step[]={16,20},offset[]={4,8};
            for(unsigned j=1;j<=m->argc;j++)
                if(m->inputs&(1u<<j))a[j]=0xdead00000000ULL+j;
            if(m->arr){
                a[m->count]=2;a[m->arr]=(uintptr_t)refs;
            }
            if(slot==18){
                a[4]=(uintptr_t)step;a[5]=(uintptr_t)offset;
            }
            Command cmd;
            assert(capture(&cmd,kind,slot,&ctx,a));
            assert(!cmd.args[0] && cmd.kind==kind && cmd.slot==slot && cmd.context==&ctx);
            for(unsigned j=1;j<=m->argc;j++){
                if(j==m->arr){
                    assert(cmd.args[j]==(uintptr_t)cmd.array && !memcmp(cmd.array,refs,sizeof refs));
                }else if(slot==18 && j>=4){
                    assert(cmd.args[j]!=a[j] && !memcmp((void *)(uintptr_t)cmd.args[j],(void *)(uintptr_t)a[j],8));
                }else assert(cmd.args[j]==a[j]);
            }
            if(m->arr){
                a[m->count]=REFS+1;
                assert(!capture(&cmd,kind,slot,&ctx,a));
                a[m->count]=1;a[m->arr]=0;
                assert(!capture(&cmd,kind,slot,&ctx,a));
            }
            tested++;
        }
    }
    printf("checked bridge signatures=%u\n",tested);
}
static unsigned lead,calls,rounds;
static _Atomic unsigned arrived,ack;
static _Atomic uint64_t until_ns;
// Exercise the unchanged release threshold as well as a two-command
// first draw followed by one full page and a short synchronous tail.
#ifdef ORI_SPLIT_FIRST_DRAW
enum { FIRST_COUNT=2 };
#else
enum { FIRST_COUNT=16 };
#endif
static unsigned producer_core,consumer_core;
static uint64_t lower_bound;
static void cpu_work(void){
    // One synthetic workload long enough to resolve Windows CPU ticks.
    uint64_t t=atomic_load(&until_ns);
    volatile uint64_t x=1;
    while(host_ticks()<t){
        for(int i=0;i<1024;i++)x=x*6364136223846793005ULL+1;
    }
}
static uint32_t draw(unsigned k,unsigned s,void *context,const uint64_t *a,void **o){
    assert(k==5 && context==&ctx && !o && !a[0]);
    unsigned index=calls++%81;
    if(!index){
        assert(gettid()!=lead && s==18 && a[2]==2);
        uint64_t *refs=(void *)(uintptr_t)a[3];
        uint32_t *strides=(void *)(uintptr_t)a[4],*offsets=(void *)(uintptr_t)a[5];
        assert(refs[0]==0x123456789abcULL && !refs[1]);
        assert(strides[0]==32 && strides[1]==16 && offsets[1]==96);
        atomic_store(&arrived,rounds);
        while(atomic_load(&ack)!=rounds)sched_yield();
        if(rounds==1){consumer_core=sched_getcpu();cpu_work();}
    }else{
        assert(s==12 && a[1]==index && a[2]==rounds && a[3]==UINT32_MAX && !a[4] && !a[5]);
        assert((gettid()==lead)==(index>=FIRST_COUNT+64));
    }
    return 0;
}
static uint32_t error_call(unsigned k,unsigned s,void *c,const uint64_t *a,void **o){
    (void)k;(void)s;(void)c;(void)a;(void)o;
    return 0x80004005u;
}
static void render(void){
    Worker *r=workers+11;
    for(unsigned f=1;f<=1560;f++){
        assert(active_worker==11 && guest_local.tid==111 && guest_local.last_error==913 && guest_local.tls[2]==78);
        assert(events[0].signaled==1 && r->wait==1);
        r->wait=0;
        events[0].signaled=0;
        if(f>480 && f<=1200){
            assert(split_rendering(&r->cpu) && split_mode==2 && early);
            assert(!split_rendering(&state.cpu));
            ++rounds;
#ifdef ORI_SPLIT_READY
            // The initial preference has expired. A draw may still resume
            // main, but only when its current wait permits the switch.
            if(rounds%3){
                split_switched(11,1);
                split_switched(1,11);
                assert(!early);
                workers[0].wait=2;
                assert(!split_main_runnable());
                events[1].signaled=1;
                events[1].mutex=1;
                assert(!split_main_runnable());
                events[1].mutex=0;
                assert(split_main_runnable()==2);
                if(rounds%3==1)workers[0].wait=0;
                assert(split_main_runnable()==(rounds%3==1 ? 1 : 2));
            }
#endif
            uint64_t refs[]={0x123456789abcULL,0};
            uint32_t stride[]={32,16},offset[]={64,96};
            uint64_t args[]={777,0,2,(uintptr_t)refs,(uintptr_t)stride,(uintptr_t)offset};
            assert(split_record(5,18,&ctx,args,draw,1)==1);
            refs[0]=stride[1]=offset[1]=0;
            for(unsigned i=1;i<=80;i++){
                uint64_t a[]={888,i,rounds,UINT64_MAX,999,888};
                int n=split_record(5,12,&ctx,a,draw,1);
                assert(n==(i==FIRST_COUNT-1?2:1));
                if(n==2){
                    split_return(&r->cpu);
                    assert(active_worker==11 && guest_local.tid==111 && calls==FIRST_COUNT+(rounds-1)*81);
                    assert(guest_local.last_error==913 && guest_local.tls[2]==78);
                }
            }
            assert(split_drain() && calls==81*rounds);
        }else assert(split_mode!=2);
        graphics_presents=f;
        ori_split_frame(f,299,f,1);
        r->wait=1;
        events[1].signaled=1;
        assert(schedule_worker(&r->cpu,0));
    }
    abort();
}
#ifdef SPLIT_HOST_TEST
static VOID WINAPI fiber(void *unused){(void)unused;render();}
#else
static _Alignas(16) unsigned char alt[1<<18];
#endif
static void setup(const char *value){
#ifdef SPLIT_HOST_TEST
    assert(!_putenv_s("ORI_SPLIT",value));
#else
    assert(!setenv("ORI_SPLIT",value,1));
#endif
}
static void gate(void){
    setup("split");
    for(unsigned i=1;i<=480;i++)split_frame(i,299,i,1,11,111,100);
    assert(split_mode==2);
}
int main(void){
    check_packets();
    lead=gettid();
    worker_count=11;
    for(unsigned i=1;i<11;i++)workers[i].suspended=1;
    Worker *r=workers+11;
#ifdef SPLIT_HOST_TEST
    workers[0].saved[0]=(uintptr_t)ConvertThreadToFiber(NULL);
    r->saved[0]=(uintptr_t)CreateFiber(1<<18,fiber,NULL);
    assert(workers[0].saved[0] && r->saved[0]);
#else
    alarm(35);
    r->saved[11]=(uintptr_t)render;
    r->saved[20]=(uintptr_t)alt+sizeof alt;
#endif
    workers[0].tid=guest_local.tid=100;guest_local.last_error=91;guest_local.tls[2]=72;
    r->tid=111;guest_init_slot(11,111);guest_slots[11].last_error=913;guest_slots[11].tls[2]=78;
    r->wait=1;r->wait_until=UINT64_MAX;
    events[0].live=events[1].live=1;
    setup("splitcost");
    for(unsigned f=1;f<=1560;f++){
        assert(active_worker==0 && guest_local.tid==100 && guest_local.last_error==91 && guest_local.tls[2]==72);
        if(split_mode==2){
            split_signal(&state.cpu,1); // No token yet.
            events[0].signaled=1;
            events[0].mutex=1;
            split_signal(&state.cpu,1);
            events[0].mutex=0;
            split_signal(&state.cpu,2);
            split_signal(&r->cpu,1);
            assert(!kicked);
            split_signal(&state.cpu,1);
            assert(active_worker==0 && submitted && kicked && rounds==f-480);
#ifdef ORI_SPLIT_READY
            assert(totals.resumes==(rounds-1)%120+1);
            if(rounds%120==0)assert(totals.late==80 && totals.event==40);
            workers[0].wait=0;events[1].signaled=0;
#endif
            while(atomic_load(&arrived)!=rounds)sched_yield();
            if(rounds==1){
                producer_core=sched_getcpu();
                atomic_store(&until_ns,host_ticks()+250000000ull);
            }
            atomic_store(&ack,rounds);
            if(rounds==1)cpu_work();
        }else events[0].signaled=1;
        workers[0].wait=2;workers[0].wait_until=UINT64_MAX;
        assert(schedule_worker(&state.cpu,0));
        if(f==481)lower_bound=totals.simultaneous_ns;
        assert(events[1].signaled && !events[0].signaled);
        events[1].signaled=0;workers[0].wait=0;
    }
    assert(rounds==720 && !split_mode && !started && !submitted);
#ifdef SPLIT_HOST_TEST
    DeleteFiber((void *)(uintptr_t)r->saved[0]);
#endif
    split_stop();
    assert(!split_supported(5,14) && !split_supported(5,15) && !split_supported(5,48));
    assert(!split_supported(10,8) && !split_supported(5,2) && !split_supported(4,12));
    gate();
    uint64_t a[]={0,1,17,0,0,0};
    assert(!split_record(5,18,&ctx,a,draw,1));
    assert(!split_record(5,8,&ctx,a,draw,1));
    assert(!split_record(5,12,NULL,a,draw,1));
    for(unsigned i=0;i<64;i++)assert(split_record(5,12,&ctx,a,error_call,0)==1);
    assert(!split_drain() && !split_record(5,12,&ctx,a,draw,1));
    split_frame(481,299,481,1,11,111,100);
    assert(!split_mode && !started);
    split_stop();
    for(int i=0;i<5;i++){
        gate();
        split_frame(i==0?482:481,i==1?298:299,i==2?0:481,i==3?0:1,11,i==4?112:111,100);
        assert(!split_mode && !started);
        split_stop();
    }
    setup("splitorder");
    for(unsigned i=1;i<=480;i++)split_frame(i,299,i,1,11,111,100);
    assert(!started && split_mode==2 && split_early());
    for(unsigned i=0;i<64;i++)assert(split_record(5,12,&ctx,a,error_call,0)==1);
    assert(!submitted && failed);
    split_stop();
    gate();
    for(unsigned i=0;i<64;i++)assert(split_record(5,12,&ctx,a,error_call,0)==1);
    split_stop();
    assert(!started && !submitted && !failed);
    printf("synthetic producerCore=%u consumerCore=%u concurrentNs=%" PRIu64 "\n",
           producer_core,consumer_core,lower_bound);
    printf("split transfers=%u commands=%u TLS=ok ordering=ok lifetime=ok cancellation=ok shutdown=ok\n",rounds,calls);
    return 0;
}
