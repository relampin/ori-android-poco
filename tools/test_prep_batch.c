// Standalone trial. The offsets model an ideal packed arena of independent
// render prefixes. No guest memory, real game objects or driver access.
#ifdef NDEBUG
#error Assertions required
#endif
#include "../android/managed/native_jobs.h"
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <stdlib.h>
#include <assert.h>

typedef struct {
    unsigned char *dst;
    const unsigned char *src;
    size_t blocks;
    unsigned count;
    int packed;
} Prep;
static uint64_t now(clockid_t c){
    struct timespec t;
    assert(clock_gettime(c,&t)==0);
    return (uint64_t)t.tv_sec*1000000000+t.tv_nsec;
}
static inline void copy(const Prep *p,unsigned a,unsigned b){
    size_t first=p->blocks*a/p->count*128, end=p->blocks*b/p->count*128;
    __atomic_thread_fence(__ATOMIC_SEQ_CST);
    memcpy(p->dst+first,p->src+first,end-first);
    __atomic_thread_fence(__ATOMIC_SEQ_CST);
}
static void run(void *job,unsigned begin,unsigned end){
    const Prep *p=job;
    if(p->packed)copy(p,begin,end);
    else for(unsigned i=begin;i<end;++i)copy(p,i,i+1);
}
int main(void){
    unsigned max=ori_jobs_start(8);
    const size_t size=(size_t)BLOCKS*128;
    assert(size<=16777216 && BLOCKS>=COPIES && COPIES>0 && max>=1 && max<=8);
    unsigned char *s=malloc(size+128),*d=malloc(size+128);
    assert(s && d);
    for(size_t i=0;i<size+128;i++)s[i]=(unsigned char)((i*131u)^(i>>11));
    puts("round,packed,limit,lanes,active,mask,wall,cpu");
    // Rotate both packing policy and lane limit. The same input spans are
    // reused after one warm-up, with canaries and a full comparison per run.
    const unsigned order[]={0,6,3,5,1,7,2,4};
    for(unsigned round=0;round<=24;round++){
        for(unsigned k=0;k<8;k++){
            unsigned mode=order[(round+k)%8],limit=1u<<(mode&3);
            Prep prep={d+64,s+11,BLOCKS,COPIES,mode>=4};
            memset(d,0x55,size+128);
            unsigned grain=(COPIES+limit-1)/limit;
            uint64_t cpu=now(CLOCK_PROCESS_CPUTIME_ID),clock=now(CLOCK_MONOTONIC);
            OriRun r=ori_jobs_run(run,&prep,COPIES,grain,limit);
            clock=now(CLOCK_MONOTONIC)-clock;
            cpu=now(CLOCK_PROCESS_CPUTIME_ID)-cpu;
            assert(r.active>=1 && r.active<=r.lanes && r.lanes<=max && r.lanes<=limit);
            assert(!memcmp(prep.src,prep.dst,size));
            for(unsigned i=0;i<64;i++)assert(d[i]==0x55 && d[size+64+i]==0x55);
            if(round)printf("%u,%u,%u,%u,%u,%u,%llu,%llu\n",round,(unsigned)prep.packed,
                limit,r.lanes,r.active,r.cpu_mask,(unsigned long long)clock,(unsigned long long)cpu);
        }
    }
    ori_jobs_stop();
    free(s);
    free(d);
}
