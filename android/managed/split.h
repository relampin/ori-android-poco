#pragma once
#include <stdint.h>

// Only the cooperative executor calls these functions. No guest CPU, stack
// pointer, or untranslated resource handle crosses the native thread boundary.
typedef uint32_t (*SplitCall)(unsigned,unsigned,void *,const uint64_t *,void **);
extern unsigned split_mode,split_owner,split_main;
void split_frame(unsigned frame,int scene,unsigned color,unsigned rcpc,
                 unsigned slot,unsigned tid,unsigned main_tid);
void split_stop(void);
int split_early(void);
int split_main_runnable(void);
void split_switched(unsigned from,unsigned to);
int split_supported(unsigned kind,unsigned slot);
int split_record(unsigned kind,unsigned slot,void *ctx,const uint64_t *args,
                 SplitCall invoke,int can_resume);
int split_drain(void);
