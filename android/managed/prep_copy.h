#pragma once
#include "logic_trial.h"
#include "scheduler.h"
#include <string.h>

// Only the cooperative render owner calls this helper. Require private
// readable source pages and a private or explicitly mapped destination.
// No other worker receives a pointer or executes a deferred copy.
static inline uint64_t ori_prep_prefix(uint64_t src,uint64_t dst,uint64_t cursor,
                                      uint64_t remaining,uint64_t blocks){
    unsigned mask=ori_logic_active;
    if(!(mask&48u) || blocks<2 || blocks!=(remaining>>7))return 0;
    uint64_t head=cursor-dst;
    if(head<16 || head>31 || remaining>65536-head)return 0;
    uint64_t n=head+remaining;
    int alias=src>UINTPTR_MAX-n || dst>UINTPTR_MAX-n ||
              (src<dst+n && dst<src+n);
    int readable=!alias && ori_guest_range(src,n,0);
    int mapped=!alias && ori_prep_contains(dst,n);
    int writable=mapped || (!alias && ori_guest_range(dst,n,1));
    int eligible=readable && writable;
    // Leave the final full iteration and all partial writes to the original
    // path. It reconstructs guest XMM state, offsets, flags and the return.
    uint64_t bytes=(blocks-1)<<7;
    if(mask&32u){
        PrepCounts *p=&ori_prep_counts;
        ++p->calls;
        p->bytes+=n;
        p->alias+=alias;
        p->eligible+=eligible;
        p->mapped+=mapped && readable;
        if(eligible)p->prefix+=bytes;
        if(!alias && !readable)++p->foreign_src;
        if(!alias && !writable)++p->foreign_dst;
    }
    if(!eligible || !(mask&16u))return 0;
    // One owner, no guest yield between reads and writes. Retain a full
    // ordering boundary on both sides of the interior transfer.
    __atomic_thread_fence(__ATOMIC_SEQ_CST);
    memcpy((void *)(uintptr_t)cursor,(const void *)(uintptr_t)(src+head),bytes);
    __atomic_thread_fence(__ATOMIC_SEQ_CST);
    ori_prep_counts.ran=1;
    return bytes;
}
