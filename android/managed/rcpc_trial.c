// Built only by --rcpc-trial. A fresh process always starts with the reference.
// Switch only between frames of a deliberately requested stationary benchmark.
#include <android/log.h>
#include <asm/hwcap.h>
#include <sys/auxv.h>
#include <stdatomic.h>
#include <stdlib.h>
#include "cpu.h"

extern void ori_standard_copy(CPU *);
extern void ori_rcpc_copy(CPU *);
static _Atomic unsigned use_rcpc;

void F_1611caa80(CPU *c) {
    if (atomic_load_explicit(&use_rcpc, memory_order_relaxed))
        ori_rcpc_copy(c);
    else
        ori_standard_copy(c);
}

void ori_trial_frame(unsigned frame, int level) {
    static int initialized, run;
    static unsigned start;
    if (!initialized) {
        initialized = 1;
        const unsigned supported = !!(getauxval(AT_HWCAP) & HWCAP_LRCPC);
        run = supported && getenv("ORI_RCPC_BENCH") != NULL;
        __android_log_print(ANDROID_LOG_INFO, "OriNative",
            "CopyTrial supported=%u run=%d", supported, run);
    }
    if (!run) return;
    if (level != 299) {
        if (start) {
            atomic_store_explicit(&use_rcpc, 0, memory_order_relaxed);
            run = 0;
            __android_log_print(ANDROID_LOG_INFO,"OriNative","CopyTrial exit frame=%u",frame);
        }
        return;
    }
    if (!start) {
        start = frame;
        __android_log_print(ANDROID_LOG_INFO,"OriNative",
            "CopyTrial start=%u on=%u off=%u",start,start+1800,start+3000);
    }
    // Keep the load, shader compilation and first 1800 frames on the reference.
    unsigned elapsed = frame - start;
    if (elapsed < 1800) return;
    unsigned next = elapsed < 3000;
    if (next != atomic_load_explicit(&use_rcpc,memory_order_relaxed)) {
        atomic_store_explicit(&use_rcpc,next,memory_order_relaxed);
        __android_log_print(ANDROID_LOG_INFO,"OriNative",
            "CopyTrial frame=%u rcpc=%u",frame,next);
    }
    if (!next) run = 0;
}
