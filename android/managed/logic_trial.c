#include "logic_trial.h"
#include "logic_block.h"
#include <android/log.h>
#include <inttypes.h>
#include <stdlib.h>
#include <string.h>

unsigned ori_logic_mask,ori_logic_active,ori_logic_fast;
unsigned ori_main_ran,ori_wide_seen;
static unsigned ori_logic_selected,ori_logic_details;
LogicCounts ori_logic_counts;
PrepCounts ori_prep_counts;
PairCounts ori_pair_counts;
ScanCounts ori_scan_counts;
PrepMap ori_prep_map;
static unsigned configured,wanted,visit,last,window,owner,play_after;
static int combined(void){return wanted==2462 || wanted==2463;}
static int steady(void){return wanted==2471 || wanted==2540 || wanted==2541 || wanted==2550;}
// Counterbalance drift across six matched windows. The first window warms
// the diagnostic timer. The final window returns to the control.
static const unsigned batch_units[]={2471,2471,2540,2541,2541,2540,2471};
static unsigned batch_window;
#ifdef ORI_PGO_USE
// A set bit in the existing per-window flags selects the unprofiled copy.
// One warm-up, then ABBA + BAAB. No changes to the renderer or the copy path.
static const unsigned pgo_controls[]={0,8,0,0,8,0,8,8,0};
static unsigned pgo_pair, pgo_window;
#endif
static unsigned batch_bits(unsigned unit){
    return unit==2541 ? 3072u : unit==2540 ? 2048u : 0u;
}
#define LOGIC(...) __android_log_print(ANDROID_LOG_INFO,"OriJobs",__VA_ARGS__)

#include <time.h>
#ifdef ORI_RENDER_LANES
extern int ori_cs_plan(unsigned);
extern uint64_t ori_cs_time(unsigned);
#else
static int ori_cs_plan(unsigned mode){return 0;}
static uint64_t ori_cs_time(unsigned tid){return 0;}
#endif

unsigned ori_lane_meter;
static unsigned cs_id;
static struct {
    uint64_t wall,cpu,cs,cs_ns,overlap_ns;
    unsigned slices,concurrent,error;
} lane;
static uint64_t lane_time(clockid_t clock){
    struct timespec now;
    if(clock_gettime(clock,&now))return 0;
    return 1+(uint64_t)now.tv_sec*1000000000+now.tv_nsec;
}
// Clock samples are nested inside the wall interval. Time charged to both
// threads beyond the interval is a lower bound on simultaneous CPU work.
// Only the diagnostic mode takes samples. No GPU time is inferred here.
void ori_lane_switch(unsigned slot){
    if(lane.wall && slot!=0){
        uint64_t cs=ori_cs_time(cs_id);
        uint64_t cpu=lane_time(CLOCK_THREAD_CPUTIME_ID);
        uint64_t wall=lane_time(CLOCK_MONOTONIC);
        if(cs<lane.cs || cpu<lane.cpu || wall<lane.wall)lane.error=1;
        else{
            uint64_t elapsed=wall-lane.wall, busy=cpu-lane.cpu, other=cs-lane.cs;
            lane.cs_ns+=other;
            lane.slices++;
            if(busy+other>elapsed && busy && other){
                uint64_t overlap=busy+other-elapsed;
                if(overlap>busy)overlap=busy;
                if(overlap>other)overlap=other;
                lane.overlap_ns+=overlap;
                lane.concurrent++;
            }
        }
        lane.wall=0;
    }else if(!lane.wall && slot==0){
        lane.wall=lane_time(CLOCK_MONOTONIC);
        lane.cpu=lane_time(CLOCK_THREAD_CPUTIME_ID);
        lane.cs=ori_cs_time(cs_id);
        if(!lane.cpu || !lane.cs || !lane.wall)lane.error=1;
    }
}

static void disable(void){
    if(wanted==2491 && !ori_cs_plan(2))LOGIC("LaneRestoreFailed");
    cs_id=ori_lane_meter=0;
    memset(&lane,0,sizeof lane);
    ori_prep_forget();
    ori_main_ran=ori_wide_seen=0;
    batch_window=0;
#ifdef ORI_PGO_USE
    pgo_window=pgo_pair=0;
#endif
    if(wanted==1330 || wanted==2463)ori_copy_mode=0;
    wanted=ori_logic_selected=ori_logic_fast=ori_logic_active=ori_logic_mask=0;
    ori_logic_counts=(LogicCounts){0};
    ori_prep_counts=(PrepCounts){0};
    ori_pair_counts=(PairCounts){0};
    ori_block_counts=(BlockCounts){0};
    ori_scan_counts=(ScanCounts){0};
}
void ori_logic_reset(void){
    disable();
    configured=visit=last=window=owner=ori_logic_details=play_after=0;
}

void ori_logic_frame(unsigned frame,int scene,unsigned color,unsigned rcpc,uint64_t presenter){
    unsigned slot=(unsigned)presenter,tid=(unsigned)(presenter>>32);
    if(!configured){
        configured=1;
        const char *kind=getenv("ORI_LOGIC");
        if(!kind)return;
        if(!strcmp(kind,"logicscan"))wanted=323;
        if(!strcmp(kind,"logic330"))wanted=330;
        if(!strcmp(kind,"logic426"))wanted=426;
        if(!strcmp(kind,"logic610"))wanted=610;
        if(!strcmp(kind,"logicpair"))wanted=1426;
        if(!strcmp(kind,"logicblock"))wanted=1330;
        if(!strcmp(kind,"logicduo") || !strcmp(kind,"logicduoplay"))wanted=2462;
        if(!strcmp(kind,"logictrio") || !strcmp(kind,"logictrioplay"))wanted=2463;
        if(!strcmp(kind,"logicsteady")){
            wanted=2471;
            const char *batch=getenv("ORI_LOGIC_BATCH");
            if(batch){
                // The staged transfer path, 426 and 610 stay fixed. Only task 0 changes.
                const char *resources=getenv("ORI_RESOURCES");
                if(!resources || strcmp(resources,"base"))wanted=0;
                else if(!strcmp(batch,"wide"))wanted=2540;
                else if(!strcmp(batch,"wide330"))wanted=2541;
                else if(!strcmp(batch,"compare")){
                    const char *timing=getenv("ORI_RESOURCE_TIMING");
                    wanted=timing && !strcmp(timing,"1")?2550:0;
                }
                else wanted=0;
            }
        }
        if(!strcmp(kind,"logicmain") || !strcmp(kind,"logicmainplay"))wanted=2470;
        play_after=combined() && (!strcmp(kind,"logicduoplay") || !strcmp(kind,"logictrioplay"));
        if(wanted==2470)play_after=!strcmp(kind,"logicmainplay");
        if(!strcmp(kind,"logicwide") || !strcmp(kind,"logicwideplay")){
            wanted=2480;
            play_after=!strcmp(kind,"logicwideplay");
        }
        if(!strcmp(kind,"logicrender") || !strcmp(kind,"logicrenderplay")){
            wanted=2490;
            play_after=!strcmp(kind,"logicrenderplay");
        }
        if(!strcmp(kind,"logicnative") || !strcmp(kind,"logicnativeplay")){
            wanted=2510;
            play_after=!strcmp(kind,"logicnativeplay");
        }
        if(!strcmp(kind,"logiclanes"))wanted=2491;
        const char *meter=getenv("ORI_WORKER_COST");
        ori_logic_details=meter && !strcmp(meter,"1");
        if((combined() || steady() || play_after) && ori_logic_details)disable();
#ifdef ORI_PGO_USE
        const char *pair=getenv("ORI_PGO_COMPARE");
        pgo_pair=wanted==2540 && pair && !strcmp(pair,"1") && !getenv("ORI_RESOURCE_TIMING");
#endif
    }
    if(!wanted)return;
    // The stage logger runs after this callback. Drain the final interval
    // before turning off the diagnostic on the next frame.
    if(wanted==2550 && batch_window==sizeof(batch_units)/sizeof(batch_units[0])){
        disable();
        return;
    }
    if(scene!=299 || !rcpc){
        if(ori_logic_selected)goto cancel;
        visit=0;
        return;
    }
    if(!visit)visit=frame;
    if(!frame || !tid || slot!=11 || color<visit || color>frame || frame-color>120 ||
       (ori_logic_selected && (frame!=last+1 || owner!=tid))){
        if(ori_logic_selected)goto cancel;
        return;
    }
    last=frame;
    if(frame%120)return;
    // Explicit play modes resume after one extra reference window. Keep
    // checking scene, frame continuity, RCpc, presenter and recent color.
    // Launching from the icon keeps the proven pair for this scene. Never
    // activate the additional 330 trial without an explicit benchmark.
    if(steady() && !ori_logic_selected){
        ori_logic_selected=wanted;
        owner=tid;
        window=12;
    }
    if((combined() || wanted==2470 || steady() || wanted==2480 || wanted==2490 || wanted==2510) && window>=12){
        if(window==12){
            window=13;
            ori_logic_fast=1;
            ori_logic_mask=16u|64u|(wanted==2510?(7168u|ORI_NATIVE_426):wanted==2490?7168u:wanted==2480?3072u:wanted==2470?1024u:0u);
            ori_logic_mask|=batch_bits(wanted);
            if(wanted==2463)ori_copy_mode=5;
            ori_logic_switch(slot);
            LOGIC("PlayStart frame=%u unit=%u",frame,wanted);
        }else{
            if(wanted==2550){
                unsigned current=batch_units[batch_window];
                if(ori_pair_counts.ran!=1 || !ori_prep_counts.ran ||
                   ori_logic_mask!=(16u|64u|batch_bits(current)) ||
                   ori_wide_seen!=(current==2471?0u:3u) || ori_main_ran!=(current==2541))goto cancel;
                LOGIC("BatchEnd frame=%u index=%u unit=%u",frame,batch_window,current);
                if(++batch_window==sizeof(batch_units)/sizeof(batch_units[0])){
                    LOGIC("BatchComplete frame=%u",frame);
                    return;
                }
                ori_logic_mask=16u|64u|batch_bits(batch_units[batch_window]);
                ori_logic_switch(slot);
            }
#ifdef ORI_PGO_USE
            if(pgo_pair){
                if(ori_wide_seen!=(pgo_controls[pgo_window]|3u))goto cancel;
                ori_wide_seen&=~8u;
            }
#endif
            if(!ori_pair_counts.ran || !ori_prep_counts.ran ||
               (wanted==2463 && !ori_block_counts.ran) ||
               (wanted==2470 && !ori_main_ran) ||
               ((wanted==2540 || wanted==2541) &&
                (ori_wide_seen!=3 || ori_main_ran!=(wanted==2541) || ori_pair_counts.ran!=1)) ||
               (wanted==2480 && (!ori_main_ran || ori_wide_seen!=3)) ||
               (wanted==2490 && (!ori_main_ran || ori_wide_seen!=7)) ||
               (wanted==2510 && (!ori_main_ran || ori_wide_seen!=7 || ori_pair_counts.ran!=2)))goto cancel;
            LOGIC("PlayActive frame=%u unit=%u",frame,wanted);
#ifdef ORI_PGO_USE
            if(pgo_pair){
                LOGIC("PgoWindow frame=%u index=%u trained=%u",frame,pgo_window,!pgo_controls[pgo_window]);
                if(++pgo_window==sizeof(pgo_controls)/sizeof(*pgo_controls))pgo_pair=0;
            }
#endif
        }
        ori_wide_seen=ori_main_ran=ori_pair_counts.ran=ori_prep_counts.ran=ori_block_counts.ran=0;
#ifdef ORI_PGO_USE
        if(pgo_pair)ori_wide_seen=pgo_controls[pgo_window];
#endif
        return;
    }
    if(!ori_logic_selected){
        ori_logic_selected=wanted;
        owner=tid;
        LOGIC("LogicStart frame=%u unit=%u details=%u owner=%u",frame,wanted,ori_logic_details,owner);
    }else{
        LogicCounts s=ori_logic_counts;
        if(wanted==2490 || wanted==2491 || wanted==2510){
            if(wanted==2491 && (ori_cs_plan(3)!=cs_id || lane.error || lane.wall ||
                               (ori_logic_details && !lane.slices))){
                LOGIC("LaneInvalid frame=%u index=%u cs=%u error=%u",frame,window,cs_id,lane.error);
                goto cancel;
            }
            LOGIC("RenderWindow frame=%u index=%u fast=%u pair=%" PRIu64 " render=%" PRIu64
                  " main=%u modules=%u cs=%u slices=%u concurrent=%u csNs=%" PRIu64 " overlapNs=%" PRIu64,
                  frame,window,ori_logic_fast,ori_pair_counts.ran,ori_prep_counts.ran,ori_main_ran,
                  ori_wide_seen,cs_id,lane.slices,lane.concurrent,lane.cs_ns,lane.overlap_ns);
            if(ori_pair_counts.ran!=(wanted==2510 && ori_logic_fast?2u:1u) || !ori_prep_counts.ran || !ori_main_ran ||
               ori_wide_seen!=((wanted==2491 || wanted==2510 || ori_logic_fast)?7u:3u))goto cancel;
        }else if(wanted==2480){
            LOGIC("WideWindow frame=%u index=%u fast=%u pair=%" PRIu64 " render=%" PRIu64 " main=%u modules=%u",
                  frame,window,ori_logic_fast,ori_pair_counts.ran,ori_prep_counts.ran,ori_main_ran,ori_wide_seen);
            if(!ori_pair_counts.ran || !ori_prep_counts.ran || !ori_main_ran ||
               ori_wide_seen!=(ori_logic_fast?3u:0u))goto cancel;
        }else if(wanted==2470){
            LOGIC("MainWindow frame=%u index=%u fast=%u pair=%" PRIu64 " render=%" PRIu64 " main=%u",
                  frame,window,ori_logic_fast,ori_pair_counts.ran,ori_prep_counts.ran,ori_main_ran);
            if(!ori_pair_counts.ran || !ori_prep_counts.ran || ori_main_ran!=ori_logic_fast)goto cancel;
        }else if(wanted==323){
            ScanCounts p=ori_scan_counts;
            LOGIC("ScanWindow frame=%u index=%u fast=%u calls=%" PRIu64 " eligible=%" PRIu64 " ran=%" PRIu64,
                  frame,window,ori_logic_fast,p.calls,p.eligible,p.ran);
        }else if(combined()){
            LOGIC("CombinedWindow frame=%u index=%u fast=%u pair=%" PRIu64 " render=%" PRIu64 " block=%" PRIu64,
                  frame,window,ori_logic_fast,ori_pair_counts.ran,ori_prep_counts.ran,ori_block_counts.ran);
            if(ori_pair_counts.ran!=ori_logic_fast || ori_prep_counts.ran!=ori_logic_fast ||
               ori_block_counts.ran!=(wanted==2463 && ori_logic_fast))goto cancel;
        }else if(wanted==1330){
            BlockCounts p=ori_block_counts;
            LOGIC("BlockWindow frame=%u index=%u fast=%u calls=%" PRIu64 " large=%" PRIu64
                  " eligible=%" PRIu64 " prefix=%" PRIu64 " ran=%" PRIu64,
                  frame,window,ori_logic_fast,p.calls,p.large,p.eligible,p.prefix,p.ran);
        }else if(wanted==1426){
            PairCounts p=ori_pair_counts;
            LOGIC("PairWindow frame=%u index=%u fast=%u calls=%" PRIu64 " used=%" PRIu64 " ran=%" PRIu64,
                  frame,window,ori_logic_fast,p.calls,p.used,p.ran);
        }else if(wanted==610){
            PrepCounts p=ori_prep_counts;
            LOGIC("PrepWindow frame=%u index=%u fast=%u calls=%" PRIu64 " bytes=%" PRIu64
                  " alias=%" PRIu64 " eligible=%" PRIu64 " prefix=%" PRIu64
                  " foreignSrc=%" PRIu64 " foreignDst=%" PRIu64 " mapped=%" PRIu64 " ran=%" PRIu64,
                  frame,window,ori_logic_fast,p.calls,p.bytes,p.alias,p.eligible,p.prefix,
                  p.foreign_src,p.foreign_dst,p.mapped,p.ran);
        }else LOGIC("LogicWindow frame=%u index=%u fast=%u calls=%" PRIu64 " items=%" PRIu64
              " small=%" PRIu64 " used=%" PRIu64,
              frame,window,ori_logic_fast,s.calls,s.items,s.short_calls,s.fast_calls);
        if(++window==12){
            LOGIC("LogicEnd frame=%u unit=%u",frame,wanted);
            if(wanted==2470 && play_after){
                ori_logic_mask=16u|64u;
                ori_logic_switch(slot);
            }
            if(!play_after)disable();
            return;
        }
    }
    // Four 360-frame arms. Zero per-call counters in a clean trial.
    ori_logic_counts=(LogicCounts){0};
    ori_prep_counts=(PrepCounts){0};
    ori_pair_counts=(PairCounts){0};
    ori_block_counts=(BlockCounts){0};
    ori_scan_counts=(ScanCounts){0};
    ori_logic_fast=window>=3 && window<9;
    ori_main_ran=ori_wide_seen=0;
    if(wanted==2490 || wanted==2491 || wanted==2510){
        if(wanted==2491){
            unsigned mode=window==3?1:window==0 || window==9?0:3;
            unsigned id=ori_cs_plan(mode);
            if(!id || (cs_id && id!=cs_id)){
                LOGIC("LaneUnavailable frame=%u index=%u cs=%u",frame,window,id);
                goto cancel;
            }
            cs_id=id;
            memset(&lane,0,sizeof lane);
            ori_lane_meter=ori_logic_details;
        }
        ori_logic_mask=16u|64u|1024u|2048u|((wanted==2491 || wanted==2510 || ori_logic_fast)?4096u:0u);
        if(wanted==2510 && ori_logic_fast)ori_logic_mask|=ORI_NATIVE_426;
        ori_logic_switch(slot);
        return;
    }
    if(wanted==2480){
        // Keep 426, 610 and 330 identical on both sides of this trial.
        ori_logic_mask=16u|64u|1024u|(ori_logic_fast?2048u:0u);
        ori_logic_switch(slot);
        return;
    }
    if(wanted==2470){
        ori_logic_mask=16u|64u|(ori_logic_fast?1024u:0u);
        ori_logic_switch(slot);
        return;
    }
    unsigned bit=wanted==330?1u:2u;
    ori_logic_mask=(ori_logic_fast?bit:0)|(ori_logic_details?bit<<2:0);
    if(wanted==323)ori_logic_mask=(ori_logic_fast?256u:0)|(ori_logic_details?512u:0);
    if(wanted==610)ori_logic_mask=(ori_logic_fast?16u:0)|(ori_logic_details?32u:0);
    if(combined()){
        ori_logic_mask=ori_logic_fast?(64u|16u):0u;
        if(wanted==2463)ori_copy_mode=ori_logic_fast?5u:0u;
    }
    if(wanted==1426)ori_logic_mask=(ori_logic_fast?64u:0)|(ori_logic_details?128u:0);
    if(wanted==1330){
        ori_logic_mask=0;
        ori_copy_mode=ori_logic_details?3u+ori_logic_fast:(ori_logic_fast?5u:0u);
    }
    ori_logic_switch(slot);
    return;
cancel:
    LOGIC("LogicCancel frame=%u unit=%u",frame,wanted);
    disable();
}
