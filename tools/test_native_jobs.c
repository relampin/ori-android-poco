// Run the real scheduler and kernels without touching any game files.
#ifdef NDEBUG
#error Test requires assertions
#endif
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <pthread.h>
#include <errno.h>
#include <string.h>
#include <time.h>
static int budget=-1;
static int launch(pthread_t *t,const pthread_attr_t *a,void *(*fn)(void *),void *arg){
    if(!budget)return EAGAIN;
    if(budget>0)--budget;
    return pthread_create(t,a,fn,arg);
}
#define ORI_SPAWN launch
#include "../android/managed/native_jobs.c"
#include "../android/managed/job_kernels.h"

static uint64_t ns(clockid_t clock){
    struct timespec t;
    assert(!clock_gettime(clock,&t));
    return t.tv_sec*1000000000ull+t.tv_nsec;
}
static void touch_range(void *p,unsigned first,unsigned end){
    _Atomic unsigned *counts=p;
    for(unsigned i=first;i<end;i++)atomic_fetch_add(&counts[i],1);
}
static void nested(void *p,unsigned first,unsigned end){
    _Atomic unsigned *counts=p;
    OriRun r=ori_jobs_run(touch_range,counts+first,end-first,1,8);
    assert(r.active==1);
}
static void check(unsigned limit){
    _Atomic unsigned counts[1031]={0};
    for(unsigned j=0;j<24;j++){
        unsigned n=(j%3)?1031:1;
        OriRun r=ori_jobs_run(j%4?touch_range:nested,counts,n,7,limit);
        assert(r.active && r.active<=r.lanes && r.lanes<=limit);
        for(unsigned i=0;i<1031;i++)assert(atomic_exchange(&counts[i],0)==(i<n));
    }
}
static void *concurrent(void *p){check(8);return NULL;}
static void trial(const char *name,OriKernel kernel,void *arg,unsigned count,unsigned grain,
                  unsigned bytes,unsigned char *dst,unsigned char *ref,unsigned repeat){
    kernel(arg,0,count);
    memcpy(ref,dst,bytes);
    for(unsigned round=0;round<repeat;round++){
        static const unsigned plan[4]={1,4,8,2};
        for(unsigned index=0;index<4;index++){
            unsigned lanes=plan[(index+round)%4];
            memset(dst,0x5a,bytes);
            uint64_t start=ns(CLOCK_MONOTONIC),cpu=ns(CLOCK_PROCESS_CPUTIME_ID);
            OriRun r=ori_jobs_run(kernel,arg,count,grain,lanes);
            cpu=ns(CLOCK_PROCESS_CPUTIME_ID)-cpu;
            uint64_t elapsed=ns(CLOCK_MONOTONIC)-start;
            assert(!memcmp(ref,dst,bytes));
            assert(r.active && r.active<=r.lanes && r.lanes<=lanes);
            printf("%s,%u,%u,%u,%u,%u,%u,%llu,%llu\n",name,bytes,round,lanes,r.lanes,
                   r.active,r.cpu_mask,(unsigned long long)elapsed,(unsigned long long)cpu);
        }
    }
}
int main(void){
    check(8);
    for(int available=0;available<=2;available++){
        budget=available;
        unsigned lanes=ori_jobs_start(8);
        assert(lanes<=1+available);
        check(lanes);
        ori_jobs_stop();
    }
    budget=-1;
    unsigned lanes=ori_jobs_start(99);
    assert(lanes>=1 && lanes<=8);
    assert(ori_jobs_start(8)==lanes);
    pthread_t other;
    assert(!pthread_create(&other,NULL,concurrent,NULL));
    check(8);
    assert(!pthread_join(other,NULL));
    size_t cap=4096*4096*4;
    unsigned char *src=malloc(cap/4+32),*dst=malloc(cap+40),*ref=malloc(cap);
    assert(src && dst && ref);
    unsigned x=12345;
    for(size_t i=0;i<cap/4+32;i++){
        x=x*1664525u+1013904223u;
        src[i]=x>>24;
    }
    puts("kernel,bytes,trial,limit,lanes,active,cpu_mask,elapsed_ns,cpu_ns");
    for(unsigned n=1024;n<=65536;n*=2){
        OriCopy job={(uintptr_t)(src+1),(uintptr_t)(dst+3)};
        memset(dst,0xf2,16*n+20);
        trial("copy330",ori_copy_rows,&job,n-1,512,16*(n-1),dst+3,ref,12);
        assert(!memcmp(dst+3,src+1,16*(n-1)));
        assert(dst[2]==0xf2 && dst[16*n+3-16]==0xf2);
    }
    for(unsigned n=256;n<=1024;n*=2){
        Bc7Rows job={src+1,dst+3,n,n*4,0,n};
        trial("bc7",ori_texture_rows,&job,n,4,64*n*n,dst+3,ref,4);
    }
    ori_jobs_stop();
    free(src);free(dst);free(ref);
    return 0;
}
