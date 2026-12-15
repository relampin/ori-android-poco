#pragma once
#include "native_jobs.h"
#include <stddef.h>
#include <stdint.h>
#include <string.h>

// For a sealed batch only. The producer owns the input, output and description
// until this call returns. Do not pass guest, D3D or mapped driver storage.
// Each producer supplies immutable contiguous input and output streams. No
// allocation, reordering of overlapping ranges or speculative guest reads.
typedef struct {
    const unsigned char *src;
    unsigned char *dst;
    size_t size;
    unsigned count;
    const uint32_t *ends;
} OriStream;
typedef struct {OriStream main,render;} OriStreams;

static inline int ori_stream_valid(OriStream s){
    if(!s.src || !s.dst || !s.ends || !s.count || s.count>65536 || s.size<s.count ||
       s.size>UINT32_MAX || (uintptr_t)s.src>UINTPTR_MAX-s.size ||
       (uintptr_t)s.dst>UINTPTR_MAX-s.size ||
       (uintptr_t)s.ends>UINTPTR_MAX-s.count*sizeof(*s.ends))return 0;
    uint32_t previous=0;
    for(unsigned i=0;i<s.count;i++){
        if(s.ends[i]<=previous || s.ends[i]>s.size)return 0;
        previous=s.ends[i];
    }
    return previous==s.size;
}
static inline int ori_stream_disjoint(OriStream a,OriStream b){
    uintptr_t dst=(uintptr_t)a.dst,src=(uintptr_t)b.src;
    uintptr_t index=(uintptr_t)b.ends;
    return (dst+a.size<=src || src+b.size<=dst) &&
           (dst+a.size<=index || index+b.count*sizeof(*b.ends)<=dst);
}
static inline void ori_stream_copy(OriStream s,unsigned begin,unsigned end){
    size_t pos=begin?s.ends[begin-1]:0;
    for(unsigned i=begin;i<end;i++){
        size_t next=s.ends[i];
        memcpy(s.dst+pos,s.src+pos,next-pos);
        pos=next;
    }
}
static inline void ori_stream_range(void *data,unsigned begin,unsigned end){
    const OriStreams *pair=data;
    unsigned n=pair->main.count;
    if(begin<n)ori_stream_copy(pair->main,begin,end<n?end:n);
    if(end>n)ori_stream_copy(pair->render,begin>n?begin-n:0,end-n);
}
static inline OriRun ori_stream_batch(OriStreams pair,unsigned lanes){
    OriStream a=pair.main,b=pair.render;
    if(!ori_stream_valid(a) || !ori_stream_valid(b) ||
       !ori_stream_disjoint(a,a) || !ori_stream_disjoint(a,b) ||
       !ori_stream_disjoint(b,a) || !ori_stream_disjoint(b,b) ||
       !((uintptr_t)a.dst+a.size<=(uintptr_t)b.dst ||
         (uintptr_t)b.dst+b.size<=(uintptr_t)a.dst))return (OriRun){0};
    // Group requests and complete exactly once for both producers.
    return ori_jobs_run(ori_stream_range,&pair,a.count+b.count,64,lanes);
}
