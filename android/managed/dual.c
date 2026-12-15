#define _GNU_SOURCE
#include "dual.h"
#include <android/log.h>
#include <pthread.h>
#include <time.h>
#include <stdlib.h>
#include <string.h>
#include <inttypes.h>

unsigned dual_mode;
DualStats dual_stats[2];
static pthread_mutex_t mutex=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t ready=PTHREAD_COND_INITIALIZER,done=PTHREAD_COND_INITIALIZER;
static pthread_t thread;
// Only the guest owner changes lifecycle and measurement state.
static unsigned started,quit,pending,issued,submitted,failed,overlaps;
static uint64_t main_start,render_start,render_end,shared_ns,wall_ns;
static uint32_t result;
static DualDraw packet;
static DualCall invoke;
static uint64_t ns(void){
    struct timespec t;
    if(clock_gettime(CLOCK_MONOTONIC,&t))return 0;
    return (uint64_t)t.tv_sec*1000000000+t.tv_nsec;
}

static void *consumer(void *ignored){
    (void)ignored;
    pthread_setname_np(pthread_self(),"OriDraw11");
    pthread_mutex_lock(&mutex);
    while(!quit){
        while(!pending && !quit)pthread_cond_wait(&ready,&mutex);
        if(quit)break;
        DualDraw d=packet;
        DualCall call=invoke;
        pthread_mutex_unlock(&mutex);
        uint64_t start=ns();
        uint32_t hr=call(d.kind,d.slot,d.context,d.args,NULL);
        uint64_t end=ns();
        pthread_mutex_lock(&mutex);
        render_start=start;
        render_end=end;
        result=hr;
        pending=0;
        pthread_cond_signal(&done);
    }
    pthread_mutex_unlock(&mutex);
    return NULL;
}

static int launch(void){
    if(!started)started=pthread_create(&thread,NULL,consumer,NULL)==0;
    return started;
}
int dual_submit(const DualDraw *d,DualCall call){
    if(dual_mode!=2 || !started || issued || !call || !d || !d->context ||
       !dual_scalar(d->kind,d->slot) || failed)return 0;
    pthread_mutex_lock(&mutex);
    packet=*d;
    invoke=call;
    issued=pending=1;
    ++submitted;
    pthread_cond_signal(&ready);
    pthread_mutex_unlock(&mutex);
    return 1;
}
void dual_enter_main(void){
    if(issued)main_start=ns();
}
// A fence ends the opportunity. Never count time spent waiting on the fence
// as overlap, and do not let a second D3D call pass an outstanding Draw.
void dual_fence(void){
    if(!issued)return;
    uint64_t end=ns();
    pthread_mutex_lock(&mutex);
    while(pending)pthread_cond_wait(&done,&mutex);
    if(result)++failed;
    if(render_start && render_end>render_start){
        wall_ns+=render_end-render_start;
        uint64_t left=main_start>render_start?main_start:render_start;
        uint64_t right=end<render_end?end:render_end;
        if(main_start && right>left){
            ++overlaps;
            shared_ns+=right-left;
        }
    }
    issued=0;
    main_start=0;
    packet=(DualDraw){0};
    invoke=NULL;
    pthread_mutex_unlock(&mutex);
}
void dual_leave_main(void){dual_fence();}
uint32_t dual_result(void){dual_fence();return result;}

static unsigned configured,enabled,last,window,owner,visit;
static void reset_counts(void){
    submitted=overlaps=0;
    shared_ns=wall_ns=0;
    memset(dual_stats,0,sizeof dual_stats);
}
void dual_stop(void){
    dual_fence();
    if(started){
        pthread_mutex_lock(&mutex);
        quit=1;
        pthread_cond_signal(&ready);
        pthread_mutex_unlock(&mutex);
        if(pthread_join(thread,NULL))__builtin_trap();
    }
    started=quit=configured=enabled=last=window=owner=visit=dual_mode=failed=0;
    reset_counts();
}

#define SAY(...) __android_log_print(ANDROID_LOG_INFO,"OriJobs",__VA_ARGS__)
void dual_frame(unsigned frame,int scene,unsigned color,unsigned rcpc,unsigned slot,unsigned tid){
    if(!configured){
        const char *p=getenv("ORI_DUAL_TRIAL");
        configured=1;
        enabled=p && !strcmp(p,"1");
    }
    if(!enabled)return;
    if(scene!=299 || !rcpc || slot!=11 || !tid){
        if(!dual_mode){visit=0;return;}
        goto cancel;
    }
    if(!visit){visit=frame;owner=tid;}
    if(color<visit || color>frame || frame-color>120 || tid!=owner ||
       (dual_mode && frame!=last+1) || failed){
        if(!dual_mode)return;
        goto cancel;
    }
    last=frame;
    if(frame%120)return;
    if(!dual_mode){
        if(!launch())goto cancel;
        SAY("DualStart frame=%u owner=%u",frame,owner);
    }else{
        for(unsigned i=0;i<2;i++){
            DualStats *s=dual_stats+i;
            SAY("DualCost frame=%u id=%u ticks=%" PRIu64 " tail=%" PRIu64
                " switches=%u waits=%u locks=%u conditions=%u yields=%u signals=%u"
                " draws=%u eligible=%u copies=%u bytes=%" PRIu64 " max=%" PRIu64,
                frame,i*11,s->ticks,s->tail,s->switches,s->waits,s->locks,s->conditions,
                s->yields,s->signals,s->draws,s->eligible,s->copies,s->bytes,s->max_bytes);
        }
        SAY("DualBatch frame=%u mode=%u sent=%u shared=%u ns=%" PRIu64 " drawNs=%" PRIu64,
            frame,dual_mode,submitted,overlaps,shared_ns,wall_ns);
        if(++window==4){
            enabled=dual_mode=0;
            SAY("DualEnd frame=%u",frame);
            return;
        }
    }
    reset_counts();
    dual_mode=window==1 || window==2 ? 2 : 1;
    return;
cancel:
    SAY("DualCancel frame=%u failed=%u",frame,failed);
    enabled=dual_mode=0;
}
