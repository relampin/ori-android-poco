#include "logic_trial.h"
#include "logic_block.h"
#include <android/log.h>
#include <inttypes.h>
#include <stdlib.h>
#include <string.h>

unsigned ori_logic_mask,ori_logic_active,ori_logic_fast;
static unsigned ori_logic_selected,ori_logic_details;
LogicCounts ori_logic_counts;
PrepCounts ori_prep_counts;
PairCounts ori_pair_counts;
PrepMap ori_prep_map;
static unsigned configured,wanted,visit,last,window,owner;
#define LOGIC(...) __android_log_print(ANDROID_LOG_INFO,"OriJobs",__VA_ARGS__)

static void disable(void){
    ori_prep_forget();
    if(wanted==1330)ori_copy_mode=0;
    wanted=ori_logic_selected=ori_logic_fast=ori_logic_active=ori_logic_mask=0;
    ori_logic_counts=(LogicCounts){0};
    ori_prep_counts=(PrepCounts){0};
    ori_pair_counts=(PairCounts){0};
    ori_block_counts=(BlockCounts){0};
}
void ori_logic_reset(void){
    disable();
    configured=visit=last=window=owner=ori_logic_details=0;
}

void ori_logic_frame(unsigned frame,int scene,unsigned color,unsigned rcpc,uint64_t presenter){
    unsigned slot=(unsigned)presenter,tid=(unsigned)(presenter>>32);
    if(!configured){
        configured=1;
        const char *kind=getenv("ORI_LOGIC");
        if(!kind)return;
        if(!strcmp(kind,"logic330"))wanted=330;
        if(!strcmp(kind,"logic426"))wanted=426;
        if(!strcmp(kind,"logic610"))wanted=610;
        if(!strcmp(kind,"logicpair"))wanted=1426;
        if(!strcmp(kind,"logicblock"))wanted=1330;
        const char *meter=getenv("ORI_WORKER_COST");
        ori_logic_details=meter && !strcmp(meter,"1");
    }
    if(!wanted)return;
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
    if(!ori_logic_selected){
        ori_logic_selected=wanted;
        owner=tid;
        LOGIC("LogicStart frame=%u unit=%u details=%u owner=%u",frame,wanted,ori_logic_details,owner);
    }else{
        LogicCounts s=ori_logic_counts;
        if(wanted==1330){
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
            disable();
            return;
        }
    }
    // Four 360-frame arms. Zero per-call counters in a clean trial.
    ori_logic_counts=(LogicCounts){0};
    ori_prep_counts=(PrepCounts){0};
    ori_pair_counts=(PairCounts){0};
    ori_block_counts=(BlockCounts){0};
    ori_logic_fast=window>=3 && window<9;
    unsigned bit=wanted==330?1u:2u;
    ori_logic_mask=(ori_logic_fast?bit:0)|(ori_logic_details?bit<<2:0);
    if(wanted==610)ori_logic_mask=(ori_logic_fast?16u:0)|(ori_logic_details?32u:0);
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
