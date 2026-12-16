#define _GNU_SOURCE
#include "split.h"
#include <inttypes.h>
#include <string.h>
#include <stdlib.h>
#ifdef SPLIT_HOST_TEST
#include "split_host.h"
#else
#include <android/log.h>
#include <pthread.h>
#include <sched.h>
#include <time.h>
#include <unistd.h>
#define REPORT(...) __android_log_print(ANDROID_LOG_INFO,"OriJobs",__VA_ARGS__)
static uint64_t stamp(clockid_t id){
    struct timespec t;
    if(clock_gettime(id,&t))return 0;
    // Zero is the "no sample" sentinel. A new thread may still have zero
    // charged CPU ticks at the first read. Bias both ends equally.
    return 1+(uint64_t)t.tv_sec*1000000000+t.tv_nsec;
}
#endif

// Two producer-owned pages, at most one published. Only the native consumer
// reads a published page. All COM lifetime operations and synchronous DX calls
// drain both pages before proceeding. No detached threads or driver callbacks.
enum { CAP=64, REFS=16 };
// The shipping trial still requires 16 commands. The optional build only
// changes the first handoff. Never move a call across a drain boundary.
#ifdef ORI_SPLIT_FIRST_DRAW
enum { MIN_BATCH=1 };
#else
enum { MIN_BATCH=16 };
#endif
typedef struct {
    unsigned slot, kind;
    void *context;
    uint64_t args[6], array[REFS];
    uint32_t stride[REFS], offset[REFS];
} Command;
typedef struct {
    SplitCall call;
    unsigned count, draws;
    Command item[CAP];
} Page;
typedef struct {
    uint64_t begin, cpu, end;
    unsigned core;
} Sample;
typedef struct {
    unsigned kicks, resumes, batches, commands, draws, inline_calls, overlap, distinct;
    unsigned late, event;
    uint64_t render_ns, simultaneous_ns, wait_ns;
} Totals;
static Totals totals;
unsigned split_mode,split_owner,split_main;
static unsigned configured,enabled,details,serial,visit,last,window;
static unsigned kicked,early,resume,failed,thread_tid,started,quitting,busy;
static Page pages[2],*staging=pages,*submitted;
static Sample logic,renderer;
static unsigned worker_error;
#ifdef ORI_SPLIT_READY
static unsigned returned;
#define READY_HEADER " ready=1"
#define READY_WINDOW " late=%u event=%u"
#define READY_ARGS ,totals.late,totals.event
#else
#define READY_HEADER ""
#define READY_WINDOW ""
#define READY_ARGS
#endif
static pthread_t thread;
static pthread_mutex_t lock=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t work=PTHREAD_COND_INITIALIZER,done=PTHREAD_COND_INITIALIZER;

static void begin_sample(Sample *s){
    s->core=sched_getcpu();
    s->begin=stamp(CLOCK_MONOTONIC);
    s->cpu=stamp(CLOCK_THREAD_CPUTIME_ID);
}
static void end_sample(Sample *s){
    uint64_t end=stamp(CLOCK_THREAD_CPUTIME_ID);
    s->end=stamp(CLOCK_MONOTONIC);
    s->cpu=s->cpu && end>=s->cpu ? end-s->cpu : 0;
}
static unsigned run_page(Page *page){
    unsigned error=0;
    for(unsigned i=0;i<page->count;i++){
        Command *cmd=page->item+i;
        // All accepted methods are void. A nonzero bridge result is an
        // exceptional failure. Never retry or issue the same draw twice.
        if(page->call(cmd->kind,cmd->slot,cmd->context,cmd->args,NULL))error=1;
    }
    return error;
}
static void *consume(void *unused){
    (void)unused;
    pthread_setname_np(pthread_self(),"OriRender11");
    pthread_mutex_lock(&lock);
    thread_tid=gettid();
    pthread_cond_signal(&done);
    while(!quitting){
        while(!busy && !quitting)pthread_cond_wait(&work,&lock);
        if(quitting)break;
        Page *page=submitted;
        pthread_mutex_unlock(&lock);
        if(details)begin_sample(&renderer);
        unsigned error=run_page(page);
        if(details)end_sample(&renderer);
        pthread_mutex_lock(&lock);
        worker_error=error;
        busy=0;
        pthread_cond_signal(&done);
    }
    pthread_mutex_unlock(&lock);
    return NULL;
}

static int launch(void){
    if(started)return 1;
    pthread_mutex_lock(&lock);
    started=pthread_create(&thread,NULL,consume,NULL)==0;
    while(started && !thread_tid)pthread_cond_wait(&done,&lock);
    pthread_mutex_unlock(&lock);
    return started;
}
static void finish(void){
    if(!submitted)return;
    if(details && logic.begin)end_sample(&logic);
    uint64_t wait=details ? stamp(CLOCK_MONOTONIC) : 0;
    pthread_mutex_lock(&lock);
    while(busy)pthread_cond_wait(&done,&lock);
    failed|=worker_error;
    submitted->count=submitted->draws=0;
    submitted=NULL;
    pthread_mutex_unlock(&lock);
    if(details){
        uint64_t end=stamp(CLOCK_MONOTONIC);
        if(wait && end>=wait)totals.wait_ns+=end-wait;
        totals.render_ns+=renderer.cpu;
        if(logic.begin && renderer.begin && logic.end && renderer.end){
            // Both CPU measurements lie inside the wall envelope. Excess
            // CPU over that envelope is a lower bound on concurrent CPU
            // time. Wall overlap alone may include two sleeping threads.
            uint64_t first=logic.begin<renderer.begin ? logic.begin : renderer.begin;
            uint64_t stop=logic.end>renderer.end ? logic.end : renderer.end;
            uint64_t cpu=logic.cpu+renderer.cpu;
            if(logic.cpu && renderer.cpu && stop>=first && cpu>stop-first){
                totals.simultaneous_ns+=cpu-(stop-first);
                totals.overlap++;
            }
            if(logic.core<CPU_SETSIZE && renderer.core<CPU_SETSIZE &&
               logic.core!=renderer.core)totals.distinct++;
        }
    }
    logic=(Sample){0};
}
static void flush_inline(void){
    if(!staging->count)return;
    failed|=run_page(staging);
    totals.inline_calls+=staging->count;
    staging->count=staging->draws=0;
}
int split_drain(void){
    finish();
    flush_inline();
    return !failed;
}
static void publish(void){
    finish();
    if(failed || serial || !started){
        flush_inline();
        return;
    }
    ++totals.batches;
    totals.commands+=staging->count;
    totals.draws+=staging->draws;
    pthread_mutex_lock(&lock);
    submitted=staging;
    staging=staging==pages ? pages+1 : pages;
    busy=1;
    pthread_cond_signal(&work);
    pthread_mutex_unlock(&lock);
}

// Explicit allowlist of D3D11 context methods with void results. Scalars,
// translated COM pointers, or arrays copied from the bridge's local storage.
// In particular Map, Unmap, Present, Release and UpdateSubresource are fences.
int split_supported(unsigned kind,unsigned slot){
    if(kind!=5 && kind!=7)return 0;
    switch(slot){
    case 7:case 8:case 9:case 10:case 11:case 12:case 13:
    case 16:case 17:case 18:case 19:case 20:case 21:case 22:case 23:
    case 24:case 25:case 26:case 31:case 32:case 33:case 36:case 38:
    case 43:return 1;
    default:return 0;
    }
}
static int capture(Command *cmd,unsigned kind,unsigned slot,void *ctx,const uint64_t *a){
    unsigned ref=0,n=0,argc=0;
    switch(slot){
    case 7:case 8:case 10:case 16:case 18:case 22:case 25:case 26:case 31:case 32:
        ref=3;n=(uint32_t)a[2];argc=3;break;
    case 9:case 11:case 23:
        ref=2;n=(uint32_t)a[3];argc=3;break;
    case 33:
        ref=2;n=(uint32_t)a[1];argc=3;break;
    case 17:case 24:case 43:argc=1;break;
    case 13:case 36:argc=2;break;
    case 12:case 19:argc=3;break;
    case 20:argc=5;break;
    case 21:argc=4;break;
    case 38:break;
    default:return 0;
    }
    if(n>REFS || (n && !a[ref]))return 0;
    if(slot==18 && n && (!a[4] || !a[5]))return 0;
    cmd->kind=kind;
    cmd->slot=slot;
    cmd->context=ctx;
    memset(cmd->args,0,sizeof cmd->args);
    for(unsigned i=1;i<=argc;i++)cmd->args[i]=(uint32_t)a[i];
    switch(slot){
    case 9:case 11:case 17:case 19:case 23:case 36:case 43:cmd->args[1]=a[1];break;
    case 33:cmd->args[3]=a[3];break;
    }
    if(ref){
        if(n)memcpy(cmd->array,(void *)(uintptr_t)a[ref],n*sizeof(uint64_t));
        cmd->args[ref]=n ? (uintptr_t)cmd->array : 0;
    }
    if(slot==18 && n){
        memcpy(cmd->stride,(void *)(uintptr_t)a[4],n*sizeof(uint32_t));
        memcpy(cmd->offset,(void *)(uintptr_t)a[5],n*sizeof(uint32_t));
        cmd->args[4]=(uintptr_t)cmd->stride;
        cmd->args[5]=(uintptr_t)cmd->offset;
    }
    return 1;
}

// Return 0 to drain and call synchronously, 1 if captured, 2 to return
// directly to the interrupted producer while this batch is in flight.
int split_record(unsigned kind,unsigned slot,void *ctx,const uint64_t *args,
                 SplitCall call,int can_resume){
    if(split_mode!=2 || !ctx || !call || failed || !split_supported(kind,slot) ||
       (staging->count && staging->call!=call))return 0;
    if(!capture(staging->item+staging->count,kind,slot,ctx,args))return 0;
    staging->call=call;
    staging->count++;
    if(slot==12 || slot==13 || slot==20 || slot==21 || slot==38)staging->draws++;
    int back=early && can_resume && staging->draws && staging->count>=MIN_BATCH;
#ifdef ORI_SPLIT_READY
    // Re-evaluate at the actual draw. The early hint expires on a frame
    // boundary or a switch. It is never authority to resume a blocked peer.
    unsigned peer=!returned && can_resume && staging->draws ? split_main_runnable() : 0;
    back=peer!=0;
#endif
    if(back || staging->count==CAP){
        publish();
        if(back && !failed){
            resume=1;
#ifdef ORI_SPLIT_READY
            returned=1;
            if(!early)resume=1+peer;
#endif
            return 2;
        }
    }
    return 1;
}
int split_early(void){
    if(split_mode!=2 || kicked || failed)return 0;
    kicked=early=1;
    ++totals.kicks;
    return 1;
}
void split_switched(unsigned from,unsigned to){
    if(from==0 && to==11 && early)return;
    if(from==11 && to==0 && resume){
        ++totals.resumes;
#ifdef ORI_SPLIT_READY
        totals.late+=resume>1;
        totals.event+=resume==3;
#endif
        early=resume=0;
        if(details && submitted)begin_sample(&logic);
        return;
    }
    early=resume=0;
    split_drain();
}

static void shutdown_thread(void){
    split_drain();
    if(started){
        pthread_mutex_lock(&lock);
        quitting=1;
        pthread_cond_signal(&work);
        pthread_mutex_unlock(&lock);
        if(pthread_join(thread,NULL))abort();
    }
    thread_tid=started=quitting=busy=worker_error=0;
}
void split_stop(void){
    shutdown_thread();
    configured=enabled=details=serial=visit=last=window=0;
    split_mode=split_owner=split_main=kicked=early=resume=failed=0;
    totals=(Totals){0};
}
void split_frame(unsigned frame,int scene,unsigned color,unsigned rcpc,
                 unsigned slot,unsigned tid,unsigned main_tid){
    if(!configured){
        configured=1;
        const char *mode=getenv("ORI_SPLIT");
        if(!mode || getenv("ORI_DUAL_TRIAL") || getenv("ORI_NATIVE_JOBS") ||
           getenv("ORI_LOGIC") || getenv("ORI_SAMPLE_CPU") || getenv("ORI_WORKER_COST") ||
           getenv("ORI_PARALLEL_BC7") || getenv("ORI_PASS_INPUTS") || getenv("ORI_ACTOR_DRAW") ||
           getenv("ORI_RCPC_BENCH") || getenv("ORI_PRESENT_BENCH") || getenv("ORI_PRESENT_PROBE") ||
           getenv("ORI_FHD"))return;
        details=!strcmp(mode,"splitcost");
        serial=!strcmp(mode,"splitorder");
        enabled=details || serial || !strcmp(mode,"split");
    }
    if(!enabled)return;
    if(scene!=299 || !rcpc || slot!=11 || !tid || !main_tid || tid==main_tid){
        if(!split_mode){visit=0;return;}
        goto cancel;
    }
    if(!visit)visit=frame;
    if(color<visit || color>frame || frame-color>120){
        if(!split_mode)return;
        goto cancel;
    }
    if(split_mode && (frame!=last+1 || split_owner!=tid || split_main!=main_tid ||
                      submitted || staging->count || failed))goto cancel;
    last=frame;
#ifdef ORI_SPLIT_READY
    returned=0;
#endif
    kicked=early=resume=0;
    if(frame%120)return;
    if(!split_mode){
        if(!serial && !launch())goto cancel;
        split_owner=tid;
        split_main=main_tid;
        REPORT("SplitStart frame=%u owner=%u main=%u thread=%u cost=%u serial=%u minBatch=%u" READY_HEADER,
               frame,tid,main_tid,thread_tid,details,serial,MIN_BATCH);
    }else{
        REPORT("SplitWindow frame=%u index=%u mode=%u kicks=%u resumes=%u batches=%u commands=%u draws=%u inline=%u overlap=%u distinct=%u renderNs=%" PRIu64 " concurrentNs=%" PRIu64 " waitNs=%" PRIu64 READY_WINDOW,
               frame,window,split_mode,totals.kicks,totals.resumes,totals.batches,
               totals.commands,totals.draws,totals.inline_calls,totals.overlap,totals.distinct,
               totals.render_ns,totals.simultaneous_ns,totals.wait_ns READY_ARGS);
        if(++window==12){
            REPORT("SplitEnd frame=%u",frame);
            enabled=split_mode=0;
            shutdown_thread();
            return;
        }
    }
    totals=(Totals){0};
    split_mode=window>=3 && window<9 ? 2 : 1;
    return;
cancel:
    REPORT("SplitCancel frame=%u failed=%u",frame,failed);
    enabled=split_mode=0;
    shutdown_thread();
}
