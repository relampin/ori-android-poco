#pragma once
#include "scheduler.h"
#include <string.h>

// Only the cooperative main task, on game-owned memory. Do not enqueue
// pointers, touch graphics mappings or change the last 16-byte iteration.
typedef struct {uint64_t calls,large,eligible,prefix,ran;} BlockCounts;
extern BlockCounts ori_block_counts;
static inline int ori_block_copy(uintptr_t src,uintptr_t dst,size_t blocks,unsigned mode){
    if(mode<3 || mode>5 || !blocks || blocks>65535)return 0;
    int details=mode!=5;
    if(details)++ori_block_counts.calls;
    if(blocks<16)return 0;
    if(details)++ori_block_counts.large;
    size_t bytes=blocks*16;
    if(!src || !dst || src>UINTPTR_MAX-bytes || dst>UINTPTR_MAX-bytes ||
       (src<dst+bytes && dst<src+bytes) ||
       !ori_guest_range(src,bytes,0) || !ori_guest_range(dst,bytes,1))return 0;
    if(details){
        ++ori_block_counts.eligible;
        ori_block_counts.prefix+=bytes-16;
    }
    if(mode==3)return 0;
    __atomic_thread_fence(__ATOMIC_SEQ_CST);
    memcpy((void *)dst,(const void *)src,bytes-16);
    __atomic_thread_fence(__ATOMIC_SEQ_CST);
    ori_block_counts.ran=1;
    return 1;
}
