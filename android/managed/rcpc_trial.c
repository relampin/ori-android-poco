// Start with the reference on every load. Java opts in on a tested device.
// Mode 1 is the original ABBA experiment. Mode 2 stays active in level 299.
#include <android/log.h>
#include <asm/hwcap.h>
#include <sys/auxv.h>
#include <stdatomic.h>
#include <stdlib.h>
#include "cpu.h"
#ifdef ORI_DUAL_TRIAL
#include "dual.h"
extern unsigned current_guest_worker(void);
#endif

extern void ori_standard_copy(CPU *);
extern void ori_rcpc_copy(CPU *);
#ifdef ORI_LOGIC_TRIAL
#include "logic_trial.h"
extern void ori_prep_copy(CPU *);
#endif
static _Atomic unsigned use_rcpc;

unsigned ori_rcpc_enabled(void){
    return atomic_load_explicit(&use_rcpc,memory_order_relaxed);
}

void F_1611caa80(CPU *c) {
#ifdef ORI_DUAL_TRIAL
    if(__builtin_expect(dual_mode!=0,0)){
        unsigned id=current_guest_worker();
        if(id==0 || id==11){
            DualStats *s=&dual_stats[id==11];
            ++s->copies;
            s->bytes+=c->r8;
            if(c->r8>s->max_bytes)s->max_bytes=c->r8;
        }
    }
#endif
    if (atomic_load_explicit(&use_rcpc, memory_order_relaxed)){
#ifdef ORI_LOGIC_TRIAL
        if(__builtin_expect((ori_logic_active&48u)!=0,0)){
            ori_prep_copy(c);
            return;
        }
#endif
        ori_rcpc_copy(c);
    }
    else
        ori_standard_copy(c);
}

void ori_trial_frame(unsigned frame, int level, unsigned last_color) {
    static int initialized, run;
    static unsigned start;
#if defined(ORI_PGO_TRAIN) || defined(ORI_PGO_USE)
    static unsigned paired, colors, previous;
#endif
    if (!initialized) {
        initialized = 1;
        const unsigned supported = !!(getauxval(AT_HWCAP) & HWCAP_LRCPC);
        if (supported) {
            if (getenv("ORI_RCPC_BENCH")) run = 1;
            else if (getenv("ORI_RCPC_PLAY")) run = 2;
        }
        __android_log_print(ANDROID_LOG_INFO, "OriNative",
            "CopyTrial supported=%u run=%d", supported, run);
#if defined(ORI_PGO_TRAIN) || defined(ORI_PGO_USE)
        paired=run==2 && (getenv("ORI_PGO_COMPARE") || getenv("ORI_PGO_DIR"));
#endif
    }
    if (!run) return;
    if (level != 299) {
#if defined(ORI_PGO_TRAIN) || defined(ORI_PGO_USE)
        colors=previous=0;
#endif
        if (start) {
            atomic_store_explicit(&use_rcpc, 0, memory_order_relaxed);
            start = 0;
            if (run == 1) run = 0;
            __android_log_print(ANDROID_LOG_INFO,"OriNative","CopyTrial exit frame=%u",frame);
        }
        return;
    }
    unsigned warmup=1200u;
#if defined(ORI_PGO_TRAIN) || defined(ORI_PGO_USE)
    // Bound startup heat only in explicit profiling/comparison sessions.
    // Count distinct PixelCopy results from this visit, never menu samples.
    if(paired)warmup=600u;
#endif
    if (!start) {
        start = frame;
        if (run == 1)
            __android_log_print(ANDROID_LOG_INFO,"OriNative",
                "CopyTrial start=%u on=%u off=%u",start,start+1800,start+3000);
        else
            __android_log_print(ANDROID_LOG_INFO,"OriNative",
                "CopyPlay start=%u earliest=%u",start,start+warmup);
    }
    // Keep the expensive transition on the reference for both paths.
    unsigned elapsed = frame - start;
#if defined(ORI_PGO_TRAIN) || defined(ORI_PGO_USE)
    if(paired && !atomic_load_explicit(&use_rcpc,memory_order_relaxed)){
        if(last_color<=start || last_color>frame || frame-last_color>120 || last_color<previous){
            colors=previous=0;
        }else if(last_color!=previous){
            colors=previous && last_color-previous<=120 ? colors+1 : 1;
            previous=last_color;
        }
        if(colors<3)return;
    }
#endif
    if (elapsed < (run == 1 ? 1800u : warmup)) return;
    if (run == 2) {
        if (atomic_load_explicit(&use_rcpc,memory_order_relaxed)) return;
        // Require a positive sample requested after the warm-up, in this visit.
        if (last_color < start + warmup || last_color > frame) return;
        __android_log_print(ANDROID_LOG_INFO,"OriNative","CopyPlay color=%u",last_color);
    }
    unsigned next = run == 2 || elapsed < 3000;
    if (next != atomic_load_explicit(&use_rcpc,memory_order_relaxed)) {
        atomic_store_explicit(&use_rcpc,next,memory_order_relaxed);
        __android_log_print(ANDROID_LOG_INFO,"OriNative",
            "CopyTrial frame=%u rcpc=%u",frame,next);
    }
    if (!next) run = 0;
}
