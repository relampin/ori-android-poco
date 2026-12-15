#pragma once
#include "cpu.h"
#ifndef BCDEC_IMPLEMENTATION
#define BCDEC_STATIC
#define BCDEC_IMPLEMENTATION
#include "../third_party/bcdec/bcdec.h"
#endif
#include "bc7_rows.h"
#include "native_jobs.h"

typedef struct {uintptr_t src,dst;} OriCopy;
static inline void ori_copy_rows(void *opaque,unsigned first,unsigned end){
    const OriCopy *c=opaque;
    // Preserve the translated 16-byte access operations including unaligned
    // barriers. The guest thread finishes the final element and register state.
    for(unsigned i=first;i<end;i++){
        XMM value=rdx(c->src+16ull*i);
        wrx(c->dst+16ull*i,value);
    }
}
static inline void ori_texture_rows(void *opaque,unsigned first,unsigned end){
    Bc7Rows rows=*(const Bc7Rows *)opaque;
    rows.begin=first;
    rows.end=end;
    bc7_decode_rows(&rows);
}
