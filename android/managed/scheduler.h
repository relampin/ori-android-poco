#pragma once
#include <stdint.h>
#include <stddef.h>
#include "native_jobs.h"

extern unsigned ori_copy_mode;
extern unsigned ori_texture_lanes,ori_texture_trial;
int ori_copy_prefix(uint64_t src,uint64_t dst,uint64_t blocks);
void ori_schedule_frame(unsigned frame,int level,unsigned color,unsigned rcpc);
void ori_schedule_stop(void);
int ori_guest_range(uintptr_t address,size_t length,int write);
