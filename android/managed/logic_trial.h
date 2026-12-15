#pragma once
#include <stdint.h>

// Owned by the cooperative executor. Update on a real switch, not on every
// copy. No guest addresses or guest stack pointers are kept across calls.
typedef struct {
    uint64_t calls,items,short_calls,fast_calls;
} LogicCounts;
extern unsigned ori_logic_mask,ori_logic_fast;
extern __attribute__((visibility("hidden"))) unsigned ori_logic_active;
extern LogicCounts ori_logic_counts;
void ori_logic_frame(unsigned frame,int scene,unsigned color,unsigned rcpc,uint64_t presenter);
void ori_logic_reset(void);

static inline void ori_logic_switch(unsigned slot){
    ori_logic_active=slot==0?ori_logic_mask:0;
}
static inline __attribute__((always_inline)) int ori_logic_use(unsigned unit,uint64_t count){
    // Bits 0..1 select a loop. Bits 2..3 enable diagnostic counters.
    const unsigned bit=unit==330?1u:2u;
    unsigned mask=ori_logic_active;
    if(__builtin_expect((mask & (bit<<2))!=0,0) && count){
        ori_logic_counts.calls++;
        ori_logic_counts.items+=count;
        ori_logic_counts.short_calls+=count<4;
        ori_logic_counts.fast_calls+=ori_logic_fast;
    }
    return (mask & bit)!=0;
}
