#pragma once
#include <stdint.h>

// A single translated worker submits a synchronous batch. Only pure native
// kernels over non-overlapping spans belong here. No guest state or yielding.
typedef void (*OriKernel)(void *job,unsigned begin,unsigned end);
enum { ORI_MAX_LANES=8 };
typedef struct {
    unsigned lanes, active, cpu_mask;
} OriRun;

unsigned ori_jobs_start(unsigned limit);
void ori_jobs_stop(void);
OriRun ori_jobs_run(OriKernel kernel,void *job,unsigned count,unsigned grain,unsigned limit);
