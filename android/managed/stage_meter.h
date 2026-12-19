#pragma once
#include "stage_probe.h"
#include <inttypes.h>
#include <string.h>
// Included once, from surface.c. One interval starts just after a Present.
// Handoffs are NOT sleeps: another translated worker can run during a wait.
unsigned ori_stage_enabled;
typedef struct {
    uint64_t start,previous,cpu[3],elapsed[ST_COUNT],mapped,peak;
    unsigned frame,owner,changes[Y_COUNT],calls[ST_COUNT],errors,failed,pairs,unpaired;
    unsigned peak_slot,peak_op;
    struct {uint64_t token,at;unsigned sub;} maps[16];
} StageFrame;
static StageFrame stages;

static void stage_cpu(unsigned owner,uint64_t now){
    if(stages.owner!=owner || !now || now<stages.previous)++stages.errors;
    else stages.cpu[owner==0?0:owner==11?1:2]+=now-stages.previous;
    stages.previous=now;
}
void ori_stage_handoff(unsigned from,unsigned to,unsigned reason){
    stage_cpu(from,diagnostic_ns(CLOCK_THREAD_CPUTIME_ID));
    stages.owner=to;
    if(reason<Y_COUNT)++stages.changes[reason];
    else ++stages.errors;
}
void ori_stage_call(unsigned op,uint64_t start,uint64_t token,unsigned sub,unsigned hr){
    uint64_t end=ori_stage_start();
    if(!start || end<start || start<stages.start || op>=ST_COUNT){++stages.errors;return;}
    ++stages.calls[op];
    stages.elapsed[op]+=end-start;
    if(op!=ST_IDLE && end-start>stages.peak){
        stages.peak=end-start;
        stages.peak_op=op;
        stages.peak_slot=stages.owner;
    }
    if(hr&0x80000000u){++stages.failed;return;}
    if(!token || (op!=ST_MAP && op!=ST_UNMAP))return;
    // Only within-frame, successful texture maps. Elapsed mapped time can
    // include decoding and other calls. Never add it to the D3D totals.
    unsigned free_index=16;
    for(unsigned i=0;i<16;i++){
        if(!stages.maps[i].token){free_index=i;continue;}
        if(stages.maps[i].token!=token || stages.maps[i].sub!=sub)continue;
        if(op==ST_UNMAP && start>=stages.maps[i].at){
            stages.mapped+=start-stages.maps[i].at;
            ++stages.pairs;
        }else ++stages.unpaired;
        stages.maps[i].token=0;
        return;
    }
    if(op==ST_MAP && free_index<16){
        stages.maps[free_index].token=token;
        stages.maps[free_index].sub=sub;
        stages.maps[free_index].at=end;
    }else ++stages.unpaired;
}
static void stage_reset(void){
    ori_stage_enabled=0;
    memset(&stages,0,sizeof stages);
}
static void stage_frame(unsigned frame,unsigned owner,int enabled,uint64_t now){
    if(!enabled){if(ori_stage_enabled)stage_reset();return;}
    StageFrame *s=&stages;
    if(ori_stage_enabled){
        stage_cpu(owner,diagnostic_ns(CLOCK_THREAD_CPUTIME_ID));
        if(frame!=s->frame+1 || !s->start || now<s->start)++s->errors;
        uint64_t wall=now>=s->start?now-s->start:0;
        for(unsigned i=0;i<16;i++)if(s->maps[i].token)++s->unpaired;
        if(wall>=100000000 || s->peak>=5000000 || s->mapped>=5000000 ||
           s->calls[ST_CREATE] || s->failed || s->errors || frame%120==0){
            // Each operation is count/microseconds. Keep one short, atomic
            // record per sampled frame. Durations are not GPU timestamps.
#define ST_FIELD(name) " " name "=%u/%" PRIu64
#define ST_VAL(id) s->calls[id],s->elapsed[id]/1000
            __android_log_print(ANDROID_LOG_INFO,"OriNative",
                "Stage53 frame=%u wall=%" PRIu64 " main=%" PRIu64 " render=%" PRIu64 " other=%" PRIu64
                ST_FIELD("create") ST_FIELD("map") ST_FIELD("unmap") ST_FIELD("copy")
                ST_FIELD("update") ST_FIELD("mips") ST_FIELD("query") ST_FIELD("flush")
                ST_FIELD("buffer") ST_FIELD("misc") ST_FIELD("sleep")
                " mapped=%u/%" PRIu64 " unmatched=%u yields=%u/%u/%u/%u/%u/%u"
                " peak=%u/%u/%" PRIu64 " failed=%u errors=%u",
                frame,wall/1000,s->cpu[0]/1000,s->cpu[1]/1000,s->cpu[2]/1000,
                ST_VAL(ST_CREATE),ST_VAL(ST_MAP),ST_VAL(ST_UNMAP),ST_VAL(ST_COPY),
                ST_VAL(ST_UPDATE),ST_VAL(ST_MIPS),ST_VAL(ST_QUERY),ST_VAL(ST_FLUSH),
                ST_VAL(ST_BUFFER),ST_VAL(ST_OTHER),ST_VAL(ST_IDLE),
                s->pairs,s->mapped/1000,s->unpaired,s->changes[Y_EVENT],s->changes[Y_MUTEX],
                s->changes[Y_CRITICAL],s->changes[Y_CONDITION],s->changes[Y_TIMER],s->changes[Y_OTHER],
                s->peak_op,s->peak_slot,s->peak/1000,s->failed,s->errors);
#undef ST_FIELD
#undef ST_VAL
        }
    }
    memset(s,0,sizeof *s);
    s->frame=frame;
    s->owner=owner;
    s->start=now;
    s->previous=diagnostic_ns(CLOCK_THREAD_CPUTIME_ID);
    if(!s->previous)++s->errors;
    ori_stage_enabled=1;
}
