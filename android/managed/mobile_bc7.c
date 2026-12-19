// bcdec (iOrange), pinned upstream commit 80859ed3b7afb1c527a2a99d70c61457bea72d0c.
// Specialize only the full 4x4 RGBA8 block loop from the verified Unity build.
#include "cpu.h"
#include <stdatomic.h>
#define BCDEC_STATIC
#define BCDEC_IMPLEMENTATION
#include "../third_party/bcdec/bcdec.h"
#include "bc7_rows.h"
#ifdef ORI_NATIVE_JOBS
#include "scheduler.h"
#include "job_kernels.h"
#endif
#ifdef ORI_BC7_THREADS
#include <stdlib.h>
#include <android/log.h>
#include <time.h>
static atomic_flag decoding=ATOMIC_FLAG_INIT;
static uint64_t decode_us(void){
    struct timespec t;
    if(clock_gettime(CLOCK_MONOTONIC,&t))return 0;
    return (uint64_t)t.tv_sec*1000000+t.tv_nsec/1000;
}
#endif
extern void F_160768840(CPU *c);
_Atomic uint64_t ori_bc7_blocks;
__attribute__((visibility("hidden"))) void ori_bc7(CPU *c){
    // The caller passes a pitch in pixels. Check signed dimensions and
    // overlap before any store. Unusual layouts retain the generic routine.
    unsigned w=(unsigned)c->rcx,h=(unsigned)c->rdx,stride=(unsigned)c->r8;
    uintptr_t src=c->r9,dst=rd64(c->rsp+40);
    if(!src || !dst || !w || !h || w>4096 || h>4096 || stride<4*w || stride>65536)
        return F_160768840(c);
    size_t input=16ull*w*h,output=4ull*stride*(4*h-1)+16ull*w;
    if(src>UINTPTR_MAX-input || dst>UINTPTR_MAX-output ||
       (src<dst+output && dst<src+input))
        return F_160768840(c);
    Bc7Rows job={(const unsigned char *)src,(unsigned char *)dst,w,stride,0,h};
#ifdef ORI_BC7_THREADS
#ifdef ORI_NATIVE_JOBS
    // Pool mode is mutually exclusive with the original three-thread test.
    if(ori_texture_lanes>1 && (uint64_t)w*h>=262144 &&
       !atomic_flag_test_and_set_explicit(&decoding,memory_order_acquire)){
        int timing=ori_texture_trial!=1;
        uint64_t start=timing?decode_us():0;
        OriRun r=ori_jobs_run(ori_texture_rows,&job,h,4,ori_texture_lanes);
        uint64_t finish=timing?decode_us():0;
        atomic_flag_clear_explicit(&decoding,memory_order_release);
        if(timing)__android_log_print(ANDROID_LOG_INFO,"OriJobs",
            "Texture blocks=%u lanes=%u active=%u cpus=%x us=%llu",w*h,r.lanes,r.active,
            r.cpu_mask,(unsigned long long)(start && finish>=start?finish-start:0));
        goto decoded;
    }
    if(ori_texture_trial==2 && (uint64_t)w*h>=262144){
        uint64_t start=decode_us();
        bc7_decode_rows(&job);
        uint64_t finish=decode_us();
        __android_log_print(ANDROID_LOG_INFO,"OriJobs",
            "Texture blocks=%u lanes=1 active=1 cpus=0 us=%llu",w*h,
            (unsigned long long)(start && finish>=start?finish-start:0));
        goto decoded;
    }
#endif
    // Keep the 1024-square case serial. It showed no speedup on the POCO.
    const char *opt=(uint64_t)w*h>=262144 ? getenv("ORI_PARALLEL_BC7") : NULL;
    if (opt && opt[0]=='1' && !opt[1] &&
        !atomic_flag_test_and_set_explicit(&decoding,memory_order_acquire)) {
        uint64_t begin=decode_us();
        unsigned lanes=bc7_run(&job,3);
        uint64_t end=decode_us();
        atomic_flag_clear_explicit(&decoding,memory_order_release);
        __android_log_print(ANDROID_LOG_INFO,"OriTextures",
            "DecodeBC7 blocks=%u lanes=%u us=%llu",w*h,lanes,
            (unsigned long long)(begin && end>=begin ? end-begin : 0));
    } else
#endif
    bc7_decode_rows(&job);
#ifdef ORI_NATIVE_JOBS
decoded:
#endif
    atomic_fetch_add_explicit(&ori_bc7_blocks,(uint64_t)w*h,memory_order_relaxed);
    // Void Win64 call, no output registers. Pop the guest return address.
    c->rsp+=8;
}
