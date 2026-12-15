// Standalone private-buffer benchmark. No game library, DXVK or save access.
#ifdef NDEBUG
#error Assertions required
#endif
#include "../android/managed/copy_batch.h"
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <assert.h>

static uint64_t now(clockid_t clock){
    struct timespec t;
    assert(!clock_gettime(clock,&t));
    return (uint64_t)t.tv_sec*1000000000+t.tv_nsec;
}
static void check(void){
    unsigned char src[256],dst[256];
    for(unsigned i=0;i<256;i++)src[i]=i;
    memset(dst,0,sizeof dst);
    uint32_t a[]={7,19,113},b[]={113};
    OriStream x={src,dst,113,3,a},y={src+113,dst+113,113,1,b};
    assert(ori_stream_batch((OriStreams){x,y},8).active==1);
    assert(!memcmp(src,dst,226) && !dst[226]);
    memset(dst,0,sizeof dst);
    for(unsigned test=0;test<9;test++){
        OriStream z=y;
        if(test==0)z.src=dst+112;
        if(test==1)z.dst=dst+112;
        if(test==2)z.dst=src+112;
        if(test==3)z.dst=(unsigned char*)a;
        if(test==4)z.src=(void*)(UINTPTR_MAX-112);
        if(test==5)z.count=0;
        if(test==6)z.ends=NULL;
        if(test==7)z.size=112;
        if(test==8)a[1]=7;
        assert(!ori_stream_batch((OriStreams){x,z},8).active);
        for(unsigned i=0;i<sizeof dst;i++)assert(!dst[i]);
    }
}
static void partition(uint32_t *out,size_t bytes,unsigned count){
    for(unsigned i=0;i<count;i++)out[i]=(i+1)*bytes/count;
}
int main(void){
    check();
    unsigned lanes=ori_jobs_start(8);
    const size_t bytes=MAIN_BYTES+RENDER_BYTES;
    unsigned char *src=malloc(bytes+32),*dst=malloc(bytes+32);
    uint32_t *a=malloc(sizeof(*a)*MAIN_COUNT),*b=malloc(sizeof(*b)*RENDER_COUNT);
    assert(src && dst && a && b && lanes>=1 && lanes<=8);
    partition(a,MAIN_BYTES,MAIN_COUNT);
    partition(b,RENDER_BYTES,RENDER_COUNT);
    unsigned seed=42;
    for(size_t i=0;i<bytes+32;i++){
        seed=seed*1664525u+1013904223u;
        src[i]=seed>>24;
    }
    OriStreams pair={{src+1,dst+3,MAIN_BYTES,MAIN_COUNT,a},
                     {src+1+MAIN_BYTES,dst+3+MAIN_BYTES,RENDER_BYTES,RENDER_COUNT,b}};
    puts("round,limit,available,active,mask,elapsed_ns,cpu_ns");
    // Two bulk copies (0) form a separate control for fully contiguous data.
    unsigned plans[]={1,4,0,8,2};
    for(unsigned round=0;round<21;round++){
        for(unsigned k=0;k<5;k++){
            unsigned limit=plans[(k+round)%5];
            memset(dst,0x5a,bytes+32);
            uint64_t cpu=now(CLOCK_PROCESS_CPUTIME_ID),start=now(CLOCK_MONOTONIC);
            OriRun r={1,1,0};
            if(limit)r=ori_stream_batch(pair,limit);
            else{
                memcpy(pair.main.dst,pair.main.src,pair.main.size);
                memcpy(pair.render.dst,pair.render.src,pair.render.size);
            }
            uint64_t elapsed=now(CLOCK_MONOTONIC)-start;
            cpu=now(CLOCK_PROCESS_CPUTIME_ID)-cpu;
            assert(r.active>=1 && r.active<=r.lanes && r.lanes<=lanes);
            assert(dst[2]==0x5a && dst[3+bytes]==0x5a && !memcmp(dst+3,src+1,bytes));
            if(round)printf("%u,%u,%u,%u,%u,%llu,%llu\n",round,limit,r.lanes,r.active,r.cpu_mask,
                            (unsigned long long)elapsed,(unsigned long long)cpu);
        }
    }
    ori_jobs_stop();
    free(src);free(dst);free(a);free(b);
}
