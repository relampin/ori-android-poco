// bcdec (iOrange), pinned upstream commit 80859ed3b7afb1c527a2a99d70c61457bea72d0c.
// Specialize only the full 4x4 RGBA8 block loop from the verified Unity build.
#include "cpu.h"
#include <stdatomic.h>
#define BCDEC_STATIC
#define BCDEC_IMPLEMENTATION
#include "../third_party/bcdec/bcdec.h"
extern void F_160768840(CPU *c);
_Atomic uint64_t ori_bc7_blocks;
__attribute__((visibility("hidden"))) void ori_bc7(CPU *c){
    // The caller passes a pitch in pixels. Check signed dimensions and
    // overlap before any store. Unusual layouts retain the generic routine.
    unsigned w=(unsigned)c->rcx,h=(unsigned)c->rdx,stride=(unsigned)c->r8;
    uintptr_t src=c->r9,dst=rd64(c->rsp+40);
    if(!src || !dst || !w || !h || w>4096 || h>4096 || stride<4*w || stride>65536)
        return F_160768840(c);
    size_t input=16ull*w*h,output=4ull*stride*(4*h-1)+16ull*w;
    if(src>UINTPTR_MAX-input || dst>UINTPTR_MAX-output ||
       (src<dst+output && dst<src+input))
        return F_160768840(c);
    for(unsigned y=0;y<h;y++) {
        unsigned char *row=(unsigned char *)(dst+16ull*stride*y);
        for(unsigned x=0;x<w;x++,src+=16){
            // Use aligned input even for packed, byte-aligned files.
            unsigned long long bits[2];
            __builtin_memcpy(bits,(void*)src,sizeof bits);
            bcdec_bc7(bits,row+16*x,4*stride);
        }
    }
    atomic_fetch_add_explicit(&ori_bc7_blocks,(uint64_t)w*h,memory_order_relaxed);
    // Void Win64 call, no output registers. Pop the guest return address.
    c->rsp+=8;
}
