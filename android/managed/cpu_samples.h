#pragma once
// Optional CPU-time sampling of the Unity thread only. This timer shares
// SIGURG with the stall detector. A timer never counts as a stall sample.
#include <time.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
#include <android/log.h>
#include "cpu_owner.h"
#define ORI_CPU_COOKIE 0x43505531
#define ORI_CPU_SLOTS 4096u
// The device truncated log messages at byte 1023. Reserve 96 bytes for
// the packet header, even with three 10-digit unsigned fields.
enum { ORI_CPU_PACKET=48 };
_Static_assert(96 + 17*ORI_CPU_PACKET <= 1023, "CPU log packet may truncate");
static timer_t sample_timer;
static int sample_live;
static _Atomic unsigned sample_count, sample_pc[ORI_CPU_SLOTS];
static _Atomic unsigned long long sample_owner[ORI_CPU_SLOTS];
static unsigned sample_first_frame, sample_sequence;

static inline int cpu_timer_signal(const siginfo_t *info){
    return info && info->si_code==SI_TIMER && info->si_value.sival_int==ORI_CPU_COOKIE;
}
static void cpu_record_pc(uintptr_t pc){
    unsigned i=atomic_load_explicit(&sample_count,memory_order_relaxed);
    uintptr_t offset=pc-stall_base;
    // Outside libboot, keep the sample in the denominator without recording a pointer.
    if(i<ORI_CPU_SLOTS){
        atomic_store_explicit(&sample_owner[i],atomic_load_explicit(&ori_cpu_owner,memory_order_relaxed),
                              memory_order_relaxed);
        atomic_store_explicit(&sample_pc[i],offset<stall_limit && offset<=UINT32_MAX ?
                              (unsigned)offset : 0,memory_order_relaxed);
    }
    atomic_store_explicit(&sample_count,i+1,memory_order_release);
}
static void cpu_timer_begin(int stage){
    struct sigevent event={0};
    event.sigev_notify=SIGEV_THREAD_ID;
    event.sigev_notify_thread_id=gettid();
    event.sigev_signo=SIGURG;
    event.sigev_value.sival_int=ORI_CPU_COOKIE;
    int rc=timer_create(CLOCK_THREAD_CPUTIME_ID,&event,&sample_timer);
    if(!rc){
        struct itimerspec rate={{0,9700000},{0,9700000}};
        rc=timer_settime(sample_timer,0,&rate,NULL);
        if(rc)timer_delete(sample_timer);
    }
    sample_live=rc==0;
    __android_log_print(ANDROID_LOG_INFO,stage?"OriNative":"OriPerf",
                        stage?"StageTimer tid=%d enabled=%d error=%d":"CpuTimer tid=%d enabled=%d error=%d",
                        gettid(),sample_live,rc?errno:0);
}
static void cpu_samples_start(void){
    if(getenv("ORI_SAMPLE_CPU"))cpu_timer_begin(0);
}
static void cpu_samples_stop(void){
    if(sample_live)timer_delete(sample_timer);
    sample_live=0;
}
#ifdef ORI_LOGIC_TRIAL
#include "stage_probe.h"
// Use the existing signal handler only while the resource diagnostic is
// active. Store slot and library-relative offset, never absolute addresses.
static int stage_samples_frame(unsigned frame){
    static int requested;
    if(!ori_stage_enabled){
        if(requested){
            cpu_samples_stop();
            requested=0;
        }
        return 0;
    }
    if(!stall_armed || !pthread_equal(pthread_self(),stall_thread))return 1;
    if(!requested){
        if(sample_live)return 0;
        requested=1;
        atomic_store(&sample_count,0);
        cpu_timer_begin(1);
        return 1;
    }
    if(!sample_live)return 1;
    unsigned n=atomic_load_explicit(&sample_count,memory_order_acquire);
    // Cover every timed frame. Retain a zero marker to distinguish a short
    // interval without a tick from a packet lost during logcat rotation.
    if(!n)__android_log_print(ANDROID_LOG_INFO,"OriNative","StageEmpty frame=%u",frame);
    if(n && n<=ORI_CPU_SLOTS){
        for(unsigned i=0;i<n;i+=ORI_CPU_PACKET){
            char buf[ORI_CPU_PACKET*18+1];
            unsigned pos=0;
            for(unsigned j=i;j<n && j<i+ORI_CPU_PACKET;j++){
                unsigned slot=(unsigned)atomic_load_explicit(&sample_owner[j],memory_order_relaxed);
                unsigned pc=atomic_load_explicit(&sample_pc[j],memory_order_relaxed);
                pos+=snprintf(buf+pos,sizeof(buf)-pos,"%x/%x,",slot,pc);
            }
            __android_log_print(ANDROID_LOG_INFO,"OriNative",
                "StagePC frame=%u index=%u total=%u data=%s",frame,i,n,buf);
        }
    }
    unsigned used=atomic_exchange_explicit(&sample_count,0,memory_order_acq_rel);
    if(used!=n || n>ORI_CPU_SLOTS)
        __android_log_print(ANDROID_LOG_INFO,"OriNative","StageDrop frame=%u samples=%u",
                            frame,n>ORI_CPU_SLOTS?used:used-n);
    return 1;
}
#endif
static void cpu_samples_frame(unsigned frame){
#ifdef ORI_LOGIC_TRIAL
    if(stage_samples_frame(frame))return;
#endif
    // Only the target thread drains the buffer. Include the serial number
    // to spot lost or repeated log lines. Flush at bounded intervals.
    if(!sample_live || frame%30 || !pthread_equal(pthread_self(),stall_thread))return;
    unsigned total=atomic_load_explicit(&sample_count,memory_order_acquire);
    unsigned n=total<ORI_CPU_SLOTS?total:ORI_CPU_SLOTS;
    for(unsigned i=0;i<n;i+=ORI_CPU_PACKET){
        unsigned end=i+ORI_CPU_PACKET<n?i+ORI_CPU_PACKET:n;
        char buf[ORI_CPU_PACKET*9+1],owners[ORI_CPU_PACKET*17+1];
        unsigned pos=0,ids=0;
        for(unsigned j=i;j<end;j++){
            pos+=snprintf(buf+pos,sizeof(buf)-pos,"%x,",atomic_load_explicit(&sample_pc[j],memory_order_relaxed));
            ids+=snprintf(owners+ids,sizeof(owners)-ids,"%llx,",
                          atomic_load_explicit(&sample_owner[j],memory_order_relaxed));
        }
        ++sample_sequence;
        __android_log_print(ANDROID_LOG_INFO,"OriPerf",
            "CpuOwners seq=%u from=%u to=%u ids=%s",sample_sequence,sample_first_frame,frame,owners);
        __android_log_print(ANDROID_LOG_INFO,"OriPerf",
            "CpuPc seq=%u from=%u to=%u pc=%s",sample_sequence,sample_first_frame,frame,buf);
    }
    unsigned used=atomic_exchange_explicit(&sample_count,0,memory_order_acq_rel);
    __android_log_print(ANDROID_LOG_INFO,"OriPerf","CpuEnd from=%u to=%u captured=%u lost=%u",
                        sample_first_frame,frame,n,used-n);
    sample_first_frame=frame+1;
}
