#pragma once
#include <stdint.h>
#define ORI_NATIVE_426 8192u

// Owned by the cooperative executor. Update on a real switch, not on every
// copy. Invalidate the write range on each switch.
typedef struct {
    uint64_t calls,items,short_calls,fast_calls;
} LogicCounts;
extern unsigned ori_logic_mask,ori_logic_fast;
extern __attribute__((visibility("hidden"))) unsigned ori_main_ran,ori_wide_seen;
extern __attribute__((visibility("hidden"))) unsigned ori_logic_active;
extern LogicCounts ori_logic_counts;
typedef struct {
    uint64_t calls,bytes,alias,eligible,prefix,foreign_src,foreign_dst,ran,mapped;
} PrepCounts;
extern PrepCounts ori_prep_counts;
typedef struct {uint64_t calls,eligible,ran;} ScanCounts;
extern __attribute__((visibility("hidden"))) ScanCounts ori_scan_counts;
typedef struct {uint64_t calls,used,ran;} PairCounts;
extern __attribute__((visibility("hidden"))) PairCounts ori_pair_counts;

// Only the immediately preceding successful D3D11 Map of a buffer may
// authorize an external destination. A switch or any COM call revokes it.
typedef struct {uint64_t begin,size;} PrepMap;
extern __attribute__((visibility("hidden"))) PrepMap ori_prep_map;
static inline void ori_prep_forget(void){
    ori_prep_map.size=0;
}
static inline void ori_prep_offer(unsigned resource,unsigned sub,unsigned mode,unsigned flags,
                                 uint64_t begin,unsigned row,unsigned depth){
    ori_prep_forget();
    // Buffer (type 20), WRITE_DISCARD or WRITE_NO_OVERWRITE. DXVK
    // returns ByteWidth for both pitches. Reject textures and partial maps.
    if((ori_logic_active&48u) && resource==20 && !sub && (mode==4 || mode==5) &&
       !flags && begin && row && row==depth && begin<=UINT64_MAX-row)
        ori_prep_map=(PrepMap){begin,row};
}
static inline int ori_prep_contains(uint64_t dst,uint64_t n){
    return n && n<=ori_prep_map.size && dst-ori_prep_map.begin<=ori_prep_map.size-n;
}
void ori_logic_frame(unsigned frame,int scene,unsigned color,unsigned rcpc,uint64_t presenter);
void ori_logic_reset(void);

extern __attribute__((visibility("hidden"))) unsigned ori_lane_meter;
__attribute__((visibility("hidden"))) void ori_lane_switch(unsigned slot);
static inline void ori_logic_switch(unsigned slot){
    if(__builtin_expect(ori_lane_meter,0))ori_lane_switch(slot);
    ori_prep_forget();
    ori_logic_active=slot==0?(ori_logic_mask&(15u|64u|128u|256u|512u|1024u|2048u|ORI_NATIVE_426)):slot==11?(ori_logic_mask&(48u|4096u)):0;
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
