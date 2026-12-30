"""Exercise the actual logic trial state machine offline on emulated ARM64."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

import lief
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_SP, UC_ARM64_REG_PC, UC_ARM64_REG_X0
from boot import FLAGS, SRC

HARNESS=r"""
#define ORI_RENDER_LANES
#define ORI_PGO_USE
#define memset __builtin_memset
#include "logic_trial.c"
static unsigned pin,fail,step,clk,overlap;
int ori_cs_plan(unsigned mode){
    if(mode==2){pin=0;return 1;}
    if(fail)return 0;
    if(mode<2)pin=mode;
    return 45;
}
uint64_t ori_cs_time(unsigned expected){
    step+=4+overlap;
    return expected==45?step:0;
}
int clock_gettime(clockid_t id,struct timespec *now){
    now->tv_sec=0;
    now->tv_nsec=(++clk)*2;
    return 0;
}
unsigned ori_copy_mode;
BlockCounts ori_block_counts;
static unsigned choice,detail,logs,scenario;
int strcmp(const char *a,const char *b){
    while(*a && *a==*b){++a;++b;}
    return (unsigned char)*a-(unsigned char)*b;
}
char *getenv(const char *key){
    if(!strcmp(key,"ORI_PGO_COMPARE"))return scenario==30?"1":0;
    if(choice==2550){
        if(!strcmp(key,"ORI_LOGIC"))return "logicsteady";
        if(!strcmp(key,"ORI_LOGIC_BATCH"))return "compare";
        if(!strcmp(key,"ORI_RESOURCES"))return scenario==1?"read":"base";
        if(!strcmp(key,"ORI_RESOURCE_TIMING"))return scenario==2?0:"1";
    }
    if(choice==2540 || choice==2541){
        if(!strcmp(key,"ORI_LOGIC"))return "logicsteady";
        if(!strcmp(key,"ORI_LOGIC_BATCH"))return scenario==10?"bad":choice==2540?"wide":"wide330";
        if(!strcmp(key,"ORI_RESOURCES"))return scenario==8?"bc7":scenario==9?0:"base";
    }
    if(!strcmp(key,"ORI_LOGIC") && choice>=2510)return choice==2510?"logicnative":"logicnativeplay";
    if(!strcmp(key,"ORI_LOGIC") && choice>=2490)
        return choice==2490?"logicrender":choice==2491?"logiclanes":"logicrenderplay";
    if(!strcmp(key,"ORI_LOGIC") && choice>=2480)
        return choice==2480?"logicwide":"logicwideplay";
    if(!strcmp(key,"ORI_LOGIC") && choice>=2470)
        return choice==2470?"logicmain":choice==2471?"logicsteady":"logicmainplay";
    if(!strcmp(key,"ORI_LOGIC"))return choice==323?"logicscan":choice==2462?"logicduo":choice==2463?"logictrio":choice==2464?"logicduoplay":
        choice==2465?"logictrioplay":choice==330?"logic330":choice==426?"logic426":choice==610?"logic610":choice==1426?"logicpair":choice==1330?"logicblock":choice?"other":0;
    return !strcmp(key,"ORI_WORKER_COST") && detail?"1":0;
}
int __android_log_print(int prio,const char *tag,const char *fmt,...){++logs;return 0;}
#define VERIFY(x) if(!(x))return __LINE__
unsigned check(unsigned mode){
    if(mode==214){
        choice=2540;
        scenario=30;
        ori_logic_reset();
        static const unsigned control[]={0,8,0,0,8,0,8,8,0,0,0};
        for(unsigned f=120;f<=1320;f++){
            ori_logic_frame(f,299,f,1,(19ull<<32)|11);
            VERIFY(ori_logic_selected==2540 && ori_logic_mask==(16u|64u|2048u));
            VERIFY((ori_wide_seen&8u)==control[f/120-1]);
            ori_pair_counts.ran=ori_prep_counts.ran=1;
            ori_wide_seen|=3;
        }
        VERIFY(!pgo_pair && logs==20);
        ori_logic_reset();
        VERIFY(!ori_wide_seen && !pgo_window);
        return 0;
    }
    if(mode>=207){
        choice=2550;
        scenario=mode-207;
        ori_logic_reset();
        const unsigned bits[]={0,0,2048,3072,3072,2048,0};
        for(unsigned f=120;f<=1080;f++){
            ori_logic_frame(f,scenario==5 && f==490?298:299,f,1,(19ull<<32)|11);
            int active=scenario!=1 && scenario!=2 && f<=960;
            if((scenario==3 && f>=480) || (scenario==4 && f>=600) ||
               (scenario==5 && f>=490) || (scenario==6 && f>=240))active=0;
            unsigned mask=bits[f>=960?6:f/120-1];
            VERIFY(ori_logic_fast==active);
            ori_logic_switch(0);VERIFY(ori_logic_active==(active?64u+mask:0));
            ori_logic_switch(11);VERIFY(ori_logic_active==(active?16:0));
            if(active){
                ori_pair_counts.ran=1;
                ori_prep_counts.ran=scenario!=6;
                ori_wide_seen=mask?(scenario==3?1:3):0;
                ori_main_ran=mask==3072 && scenario!=4;
            }
        }
        VERIFY(!ori_logic_active && !batch_window && !wanted);
        return 0;
    }
    if(mode>=185){
        choice=2540+(mode-185)%2;
        scenario=(mode-185)/2;
        detail=scenario==1;
        ori_logic_reset();
        for(unsigned f=120;f<=600;f++){
            unsigned tid=scenario==6 && f==301?20:19;
            unsigned color=scenario==7 && f==301?180:f;
            ori_logic_frame(f,scenario==2 && f==301?300:299,color,
                            !(scenario==3 && f==301),((uint64_t)tid<<32)|11);
            int active=!detail && scenario<8;
            if((scenario==2 || scenario==3 || scenario==6 || scenario==7) && f>=301)active=0;
            if((scenario==4 || scenario==5) && f>=360)active=0;
            VERIFY(ori_logic_fast==active);
            ori_logic_switch(0);
            VERIFY(ori_logic_active==(active?64u+2048u+1024u*(choice==2541):0));
            ori_logic_switch(12);VERIFY(!ori_logic_active);
            ori_logic_switch(11);VERIFY(ori_logic_active==(active?16:0));
            if(active){
                ori_pair_counts.ran=ori_prep_counts.ran=1;
                ori_main_ran=(choice==2541)^(scenario==4 && f>=240);
                ori_wide_seen=scenario==5 && f>=240?1:3;
            }
        }
        ori_logic_reset();
        VERIFY(!ori_logic_mask && !ori_logic_active && !ori_wide_seen);
        return 0;
    }
    if(mode>=171){
        int play=(mode-171)%2,reason=(mode-171)/2;
        choice=2510+play;
        detail=reason==1;
        ori_logic_reset();
        for(unsigned f=120;f<=1920;f++){
            ori_logic_frame(f,reason==2 && f==701?298:299,f,!(reason==3 && f==501),(19ull<<32)|11);
            int active=!(play && detail) && (play || f<1560);
            if((reason==2 && f>=701)||(reason==3 && f>=501)||(reason==4 && f>=600)||
               (reason==5 && f>=360)||(reason==6 && play && f>=1800))active=0;
            int native=active && ((f>=480 && f<1200)||(play && f>=1680));
            ori_logic_switch(0);
            VERIFY(ori_logic_active==(active?64+1024+2048:0)+(native?8192:0));
            ori_logic_switch(2);VERIFY(!ori_logic_active);
            ori_logic_switch(11);VERIFY(ori_logic_active==(active?4112:0));
            if(active){
                ori_pair_counts.ran=native && reason!=4 && !(reason==6 && f>=1680)?2:1;
                ori_main_ran=ori_prep_counts.ran=1;
                ori_wide_seen=reason==5 && f>=240?3:7;
            }
        }
        ori_logic_reset();
        return 0;
    }
    if(mode>=147){
        unsigned reason=(mode-147)/3;
        choice=2490+(mode-147)%3;
        int lanes=choice==2491,play=choice==2492;
        overlap=reason==7;
        detail=reason==1 || overlap;
        uint64_t tag=(19ull<<32)|11;
        ori_logic_reset();
        for(unsigned f=120;f<=1920;f++){
            fail=reason==6 && f>=700;
            ori_logic_frame(f,reason==2 && f==701?298:299,f,1,tag);
            int active=!(detail && play) && (f<1560 || play);
            if((reason==2 && f>=701)||(reason==3 && f>=600)||(reason==4 && f>=360)||
               (reason==5 && play && f>=1800)||(reason==6 && lanes && f>=720))active=0;
            int trial=f>=480 && f<1200;
            int extra=active && (lanes || trial || (play && f>=1680));
            VERIFY(pin==(lanes && active && trial));
            VERIFY(ori_lane_meter==(lanes && active && detail));
            ori_logic_switch(0);
            VERIFY(ori_logic_active==(active?64u+1024u+2048u:0u));
            ori_logic_switch(2);VERIFY(!ori_logic_active && !ori_copy_mode);
            ori_logic_switch(11);VERIFY(ori_logic_active==(active?16u:0u)+(extra?4096u:0u));
            if(ori_lane_meter)VERIFY(lane.cs_ns==(4+overlap)*lane.slices && lane.slices>0 &&
                                      lane.overlap_ns==overlap*lane.slices && lane.concurrent==overlap*lane.slices);
            if(active){
                ori_pair_counts.ran=1;
                ori_prep_counts.ran=!(reason==4 && f>=240);
                ori_main_ran=1;
                ori_wide_seen=(reason==3 && f>=480) || (reason==5 && f>=1680)?3:extra?7:3;
            }
        }
        ori_logic_reset();
        VERIFY(!pin && !ori_lane_meter && !ori_logic_active && !ori_wide_seen);
        return 0;
    }
    if(mode>=121){
        unsigned play=(mode-121)%2,reason=(mode-121)/2;
        choice=2480+play;
        detail=reason==1;
        uint64_t tag=(19ull<<32)|11;
        ori_logic_reset();
        for(unsigned f=120;f<=1920;f++){
            ori_logic_frame(f+(reason==10 && f==614),reason==2 && f==701?298:299,
                            reason==3 && f==741?f-121:f,!(reason==4 && f==383),
                            tag+(reason==5 && f==445?(1ull<<32):0));
            int active=!(detail && play) && (f<1560 || play);
            if((reason==2 && f>=701)||(reason==3 && f>=741)||(reason==4 && f>=383)||
               (reason==5 && f>=445)||(reason>=6 && reason<=8 && f>=600)||
               (reason==9 && f>=360)||(reason==10 && f>=614)||
               (reason==11 && f>=1800)||(reason==12 && f>=240))active=0;
            int extra=active && ((f>=480 && f<1200) || (play && f>=1680));
            ori_logic_switch(0);
            VERIFY(ori_logic_active==(active?64u+1024u:0u)+(extra?2048u:0u));
            ori_logic_switch(2);VERIFY(!ori_logic_active && !ori_copy_mode);
            ori_logic_switch(11);VERIFY(ori_logic_active==(active?16u:0u));
            if(active){
                ori_pair_counts.ran=1;
                ori_prep_counts.ran=!(reason==9 && f>=240);
                ori_main_ran=!(reason==8 && f>=480);
                ori_wide_seen=extra?(reason==6?1:reason==7?2:reason==11 && f>=1680?0:3):reason==12;
            }
        }
        ori_logic_reset();
        VERIFY(!ori_logic_active && !ori_wide_seen && !ori_main_ran);
        return 0;
    }
    if(mode>=100){
        unsigned variant=(mode-100)%3,reason=(mode-100)/3;
        choice=2470+variant;
        unsigned steady=variant==1,play=variant==2;
        detail=reason==1;
        uint64_t tag=(19ull<<32)|11;
        ori_logic_reset();
        for(unsigned f=120;f<=1920;f++){
            ori_logic_frame(f,reason==2 && f==701?298:299,reason==3 && f==741?f-121:f,1,
                            tag+(reason==4 && f==383?1:0));
            int active=!(detail && (steady || play)) &&
                       (steady || f<1560 || play);
            if((reason==2 && f>=701)||(reason==3 && f>=741)||(reason==4 && f>=383)||
               (reason==5 && f>=360)||(reason==6 && f>=600 && !steady))active=0;
            int extra=active && !steady && ((f>=480 && f<1200) || (play && f>=1680));
            ori_logic_switch(0);
            VERIFY(ori_logic_active==(active?64u:0u)+(extra?1024u:0u));
            ori_logic_switch(2);VERIFY(!ori_logic_active && !ori_copy_mode);
            ori_logic_switch(11);VERIFY(ori_logic_active==(active?16u:0u));
            if(active){
                ori_pair_counts.ran=!(reason==5 && f>=240);
                ori_prep_counts.ran=1;
                ori_main_ran=extra && reason!=6;
            }
        }
        ori_logic_reset();
        VERIFY(!ori_logic_active && !ori_main_ran);
        return 0;
    }
    unsigned scan=mode>=86;
    if(scan)mode=(mode-86)*2;
    if(mode>=70){
        unsigned play=(mode-70)&2,trio=mode&1,reason=(mode-70)>>2;
        choice=2462+((mode-70)&3);
        detail=reason==1;
        uint64_t tag=(13ull<<32)|11;
        ori_logic_reset();
        for(unsigned i=120;i<=1800;i++){
            ori_logic_frame(i,reason==3 && i==1745?298:299,i,1,tag);
            int active=!detail && ((i>=480 && i<1200) ||
                (play && i>=1680 && !(reason==3 && i>=1745)));
            if(reason==2 && i>=600)active=0;
            ori_logic_switch(0);VERIFY(ori_logic_active==(active?64u:0u));
            ori_logic_switch(2);VERIFY(!ori_logic_active);
            ori_logic_switch(11);VERIFY(ori_logic_active==(active?16u:0u));
            VERIFY(ori_copy_mode==(active && trio?5u:0u));
            if(active){
                ori_prep_counts.ran=1;
                if(reason!=2)ori_pair_counts.ran=1;
                if(trio)ori_block_counts.ran=1;
            }
        }
        if(play && !reason){VERIFY(ori_logic_fast && window==13);}
        else{VERIFY(!ori_logic_mask && !ori_logic_active && !ori_copy_mode && !wanted);}
        ori_logic_reset();
        VERIFY(!ori_logic_active && !ori_copy_mode && !play_after);
        return 0;
    }
    choice=scan?323:mode>=56?1330:mode>=42?1426:mode>=28?610:(mode & 1)?426:330;
    if(mode>=28)mode=(mode%14)*2;
    detail=(mode>>1)&1;
    unsigned reason=mode>>2;
    uint64_t tag=(13ull<<32)|11;
    for(unsigned i=0;i<2;++i){
        unsigned old=choice;
        choice=i;
        ori_logic_reset();
        ori_logic_frame(120,299,120,1,tag);
        VERIFY(!logs && !ori_logic_selected);
        choice=old;
    }
    ori_logic_reset();
    ori_logic_frame(120,8,120,1,tag);
    ori_logic_frame(240,299,240,0,tag);
    ori_logic_frame(360,299,240,1,tag);
    ori_logic_frame(480,299,481,1,tag);
    ori_logic_frame(600,299,600,1,11);
    ori_logic_frame(720,299,720,1,tag-1);
    VERIFY(!logs && !ori_logic_selected);
    unsigned start=840;
    ori_logic_frame(start,299,start,1,tag);
    VERIFY(logs==1 && ori_logic_selected==choice && ori_logic_active==(choice==610?32u*detail:0));
    for(unsigned f=1;f<=1440;f++){
        unsigned fast=f>360 && f<=1080;
        VERIFY(ori_logic_fast==fast);
        if(choice==323){
            VERIFY(!ori_logic_active);
            ori_logic_switch(0);
            VERIFY(ori_logic_active==256u*fast+512u*detail);
            VERIFY(!ori_logic_use(330,1) && !ori_logic_use(426,5));
            ori_logic_switch(11);VERIFY(!ori_logic_active);
        }else if(choice==1330){
            VERIFY(!ori_logic_active && ori_copy_mode==(detail?3u+fast:(fast?5u:0u)));
            ori_logic_switch(0);VERIFY(!ori_logic_active);
            ori_logic_switch(11);VERIFY(!ori_logic_active);
        }else if(choice==1426){
            VERIFY(!ori_logic_active);
            ori_logic_switch(0);
            VERIFY(ori_logic_active==64u*fast+128u*detail);
            VERIFY(!ori_logic_use(330,4) && !ori_logic_use(426,3));
            ori_logic_switch(1);VERIFY(!ori_logic_active);
            ori_logic_switch(11);VERIFY(!ori_logic_active);
        }else if(choice==610){
            VERIFY(ori_logic_active==(16u*fast+32u*detail));
            ori_prep_offer(20,0,4,0,4096,256,256);
            VERIFY(ori_prep_contains(4096,256)==!!ori_logic_active);
            VERIFY(!ori_prep_contains(4095,1) && !ori_prep_contains(4096,257));
            VERIFY(!ori_prep_contains(4352,1) && !ori_prep_contains(4096,0));
            ori_prep_offer(21,0,4,0,4096,256,256);
            VERIFY(!ori_prep_map.size);
            ori_prep_offer(20,1,4,0,4096,256,256);
            VERIFY(!ori_prep_map.size);
            ori_prep_offer(20,0,1,0,4096,256,256);
            VERIFY(!ori_prep_map.size);
            ori_prep_offer(20,0,4,1,4096,256,256);
            VERIFY(!ori_prep_map.size);
            ori_prep_offer(20,0,4,0,4096,256,257);
            VERIFY(!ori_prep_map.size);
            ori_prep_offer(20,0,4,0,UINT64_MAX-1,256,256);
            VERIFY(!ori_prep_map.size);
            ori_prep_offer(20,0,5,0,4096,256,256);
            VERIFY(ori_prep_contains(4351,1)==!!ori_logic_active);
            ori_logic_switch(0);VERIFY(!ori_logic_active && !ori_prep_map.size);
            ori_logic_switch(2);VERIFY(!ori_logic_active);
            ori_logic_switch(11);VERIFY(ori_logic_active==(16u*fast+32u*detail));
            VERIFY(!ori_logic_use(330,9) && !ori_logic_use(426,9));
        }else{
        VERIFY(!ori_logic_active);
        ori_logic_switch(0);
        VERIFY(!ori_logic_use(choice==330?426:330,9));
        VERIFY(!!ori_logic_use(choice,9)==fast);
        VERIFY(!!ori_logic_use(choice,2)==fast);
        unsigned expected=detail*(1+(f-1)%120);
        VERIFY(ori_logic_counts.calls==2*expected && ori_logic_counts.items==11*expected);
        VERIFY(ori_logic_counts.short_calls==expected && ori_logic_counts.fast_calls==fast*2*expected);
        ori_logic_switch(2);
        VERIFY(!ori_logic_use(choice,3));
        ori_logic_switch(11);
        VERIFY(!ori_logic_use(choice,2));
        }
        unsigned frame=start+f;
        if(f==412 && reason){
            ori_logic_frame(frame+(reason==1),reason==2?8:299,reason==3?frame-121:frame,
                            reason!=4,tag+(reason==5?1:reason==6?1ull<<32:0));
            VERIFY(!ori_logic_selected && !ori_logic_mask && logs==5);
            break;
        }
        ori_logic_frame(frame,299,frame-(f%100),1,tag);
    }
    ori_logic_frame(2400,299,2400,1,tag);
    ori_logic_switch(0);
    VERIFY(!ori_copy_mode && !ori_logic_active && !ori_logic_fast && !ori_logic_selected && logs==(reason?5:14));
    return 0;
}
"""

with TemporaryDirectory() as tmp:
    path=Path(tmp)/"logic-test"
    subprocess.run([*FLAGS,"-I",SRC/"managed","-static","-nostdlib",
                    "-Wl,-e,check","-Wl,--image-base=0x4000000","-x","c","-","-o",path],
                   input=HARNESS,text=True,check=True)
    elf=lief.parse(str(path))
    for mode in range(215):
        cpu=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
        cpu.mem_map(0x4000000,0x200000)
        for seg in elf.segments:
            if seg.type==lief.ELF.Segment.TYPE.LOAD:
                cpu.mem_write(seg.virtual_address,bytes(seg.content))
        stop=0x41ffff0
        cpu.reg_write(UC_ARM64_REG_X0,mode)
        cpu.reg_write(UC_ARM64_REG_LR,stop)
        cpu.reg_write(UC_ARM64_REG_SP,stop-32)
        cpu.emu_start(elf.get_symbol("check").value,stop,count=1000000)
        assert cpu.reg_read(UC_ARM64_REG_PC)==stop
        status=cpu.reg_read(UC_ARM64_REG_X0)
        assert status==0,(mode,status,HARNESS.splitlines()[status-1])
    print("215 ARM64 schedules passed, including the paired PGO control")
