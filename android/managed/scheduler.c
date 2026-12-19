#include "scheduler.h"
#include "logic_block.h"
BlockCounts ori_block_counts;
#include "job_kernels.h"
#include <android/log.h>
#include <stdlib.h>
#include <string.h>
#include <inttypes.h>

extern unsigned current_guest_worker(void);
unsigned ori_texture_lanes,ori_copy_mode,ori_texture_trial;
static unsigned started,trial,lanes,window,previous;
static struct {
    unsigned calls,large,rejected,ran,max_active,cpus;
    uint64_t bytes,eligible,scheduled;
} stats;
#define REPORT(...) __android_log_print(ANDROID_LOG_INFO,"OriJobs",__VA_ARGS__)

// Called by the current guest owner only, never from the pool. Keep the final
// element on the guest thread to preserve XMM0, end addresses and flags.
int ori_copy_prefix(uint64_t src,uint64_t dst,uint64_t blocks){
    if(!ori_copy_mode || current_guest_worker()!=0)return 0;
    if(ori_copy_mode>=3)return ori_block_copy(src,dst,blocks,ori_copy_mode);
    if(!src || !dst || !blocks || blocks>65535)return 0;
    size_t bytes=blocks*16;
    stats.calls++;
    stats.bytes+=bytes;
    if(blocks<32768)return 0;
    stats.large++;
    if(src>UINTPTR_MAX-bytes || dst>UINTPTR_MAX-bytes ||
       (src<dst+bytes && dst<src+bytes) ||
       !ori_guest_range(src,bytes,0) || !ori_guest_range(dst,bytes,1)){
        stats.rejected++;
        return 0;
    }
    stats.eligible+=bytes;
    if(ori_copy_mode!=2 || lanes<2)return 0;
    OriCopy job={src,dst};
    OriRun r=ori_jobs_run(ori_copy_rows,&job,(unsigned)blocks-1,512,4);
    stats.ran++;
    stats.scheduled+=bytes-16;
    if(r.active>stats.max_active)stats.max_active=r.active;
    stats.cpus|=r.cpu_mask;
    return 1;
}

void ori_schedule_frame(unsigned frame,int level,unsigned color,unsigned rcpc){
    if(!started){
        started=1;
        const char *option=getenv("ORI_NATIVE_JOBS");
        if(option && !strcmp(option,"textures")){
            ori_texture_lanes=ori_jobs_start(8);
            REPORT("Pool textures=%u",ori_texture_lanes);
        }else if(option && !strcmp(option,"copy")){
            trial=1;
            lanes=ori_jobs_start(4);
            REPORT("Pool copy=%u",lanes);
        }
    }
    if(!trial || trial==2)return;
    if(level!=299 || !rcpc || !color || color>frame || frame-color>120 ||
       (previous && frame!=previous+1)){
        if(ori_copy_mode){
            REPORT("Cancel frame=%u window=%u",frame,window);
            trial=2;
            ori_copy_mode=0;
        }
        previous=frame;
        return;
    }
    previous=frame;
    if(frame%120)return;
    if(ori_copy_mode){
        REPORT("Batch frame=%u window=%u mode=%u calls=%u large=%u rejected=%u "
               "ran=%u active=%u cpus=%x bytes=%" PRIu64 " eligible=%" PRIu64 " scheduled=%" PRIu64,
               frame,window,ori_copy_mode,stats.calls,stats.large,stats.rejected,
               stats.ran,stats.max_active,stats.cpus,stats.bytes,stats.eligible,stats.scheduled);
        window++;
    }
    memset(&stats,0,sizeof stats);
    // Two consecutive windows per arm. No treatment remains active after ABBA.
    static const unsigned plan[]={1,1,2,2,2,2,1,1};
    if(window==sizeof(plan)/sizeof(*plan)){
        ori_copy_mode=0;
        trial=2;
        REPORT("Complete frame=%u",frame);
    }else{
        ori_copy_mode=plan[window];
        REPORT("Begin frame=%u window=%u mode=%u",frame,window,ori_copy_mode);
    }
}

void ori_schedule_stop(void){
    if(ori_texture_lanes || lanes)ori_jobs_stop();
    started=trial=lanes=window=previous=ori_texture_lanes=ori_texture_trial=ori_copy_mode=0;
    memset(&stats,0,sizeof stats);
}
