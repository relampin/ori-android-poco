#pragma once
#include <stdint.h>
// All list operations run under the original DXVK allocator mutex.
// Concurrent readers only sample numerical counters.
namespace ori_pool {
static uint64_t allocated,used,peak,returned;
static inline void add(uint64_t n) {
    const uint64_t value=__atomic_add_fetch(&allocated,n,__ATOMIC_RELAXED);
    uint64_t current=__atomic_load_n(&peak,__ATOMIC_RELAXED);
    while(value>current && !__atomic_compare_exchange_n(&peak,&current,value,true,
                                              __ATOMIC_RELAXED,__ATOMIC_RELAXED)){}
}
static inline void release(uint64_t n) { __atomic_fetch_sub(&allocated,n,__ATOMIC_RELAXED); }
static inline void bind(uint64_t n) { __atomic_fetch_add(&used,n,__ATOMIC_RELAXED); }
static inline void unbind(uint64_t n) { __atomic_fetch_sub(&used,n,__ATOMIC_RELAXED); }

template<typename List, typename Chunk>
static void trim(List& chunks,Chunk* candidate) {
    if(chunks.size()<2 || !candidate->oriIdleBytes())return;
    // Retain at most one fully idle chunk of each type to avoid repeated
    // vkAllocateMemory on transient workloads. Prefer a smaller idle chunk.
    auto drop=chunks.end();
    uint64_t size=0;
    unsigned idle=0;
    for(auto it=chunks.begin();it!=chunks.end();++it) {
        auto unused=(*it)->oriIdleBytes();
        if(!unused)continue;
        idle++;
        if(unused>size){drop=it;size=unused;}
    }
    if(idle>1 && drop!=chunks.end()){
        chunks.erase(drop);
        __atomic_fetch_add(&returned,size,__ATOMIC_RELAXED);
    }
}
}
extern "C" __attribute__((visibility("default"))) void oriGpuBytes(uint64_t* out){
    out[0]=__atomic_load_n(&ori_pool::allocated,__ATOMIC_RELAXED);
    out[1]=__atomic_load_n(&ori_pool::used,__ATOMIC_RELAXED);
    out[2]=__atomic_load_n(&ori_pool::peak,__ATOMIC_RELAXED);
    out[3]=__atomic_load_n(&ori_pool::returned,__ATOMIC_RELAXED);
}
