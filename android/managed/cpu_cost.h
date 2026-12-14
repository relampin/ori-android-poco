#pragma once
#include <stdint.h>

// Updated on the single Unity thread. These are window totals, not means.
typedef struct {
    uint64_t eh_ticks, sleep_ns, requested_ns;
    unsigned measured, skipped, sleeps, interrupted;
} CpuCost;
typedef struct {
    uint64_t tick;
    unsigned switches, frame;
} ThrowStart;

// Non-local transfers can cross another throw or a cooperative switch.
// Ignore unmatched resumes and intervals containing another worker's CPU.
static inline void cost_resume(CpuCost *cost,ThrowStart *pending,uint64_t now,
                               unsigned switches,unsigned frame){
    if(pending->tick && now>=pending->tick && pending->switches==switches &&
       pending->frame==frame){
        cost->eh_ticks+=now-pending->tick;
        cost->measured++;
    }else cost->skipped++;
    pending->tick=0;
}
static inline void cost_sleep(CpuCost *cost,uint64_t requested,uint64_t a,uint64_t b,int rc){
    cost->sleeps++;
    cost->requested_ns+=requested;
    if(rc)cost->interrupted++;
    if(b>=a)cost->sleep_ns+=b-a;
}
static inline int cost_window(CpuCost *cost,unsigned frame,CpuCost *out){
    if(!frame || frame%120)return 0;
    *out=*cost;
    *cost=(CpuCost){0};
    return 1;
}
