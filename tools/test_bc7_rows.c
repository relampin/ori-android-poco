// Standalone Android test with synthetic blocks only. No APK, assets or saves.
#ifdef NDEBUG
#error Tests require active assertions
#endif
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <pthread.h>
#include <stdint.h>


static _Thread_local int budget=-1;
static int spawn(pthread_t *t,const pthread_attr_t *a,void *(*fn)(void *),void *job){
    if (budget==0) return EAGAIN;
    if (budget>0) budget--;
    return pthread_create(t,a,fn,job);
}
#define ORI_BC7_THREADS
#define pthread_create spawn
#include "../android/managed/mobile_bc7.c"
#undef pthread_create
static unsigned fallback;
void F_160768840(CPU *ctx){ fallback++; }

static uint64_t ns(clockid_t id) {
    struct timespec t;
    assert(!clock_gettime(id,&t));
    return 1000000000ull*t.tv_sec+t.tv_nsec;
}

static void check(unsigned w,unsigned h,unsigned pad,unsigned bench) {
    const unsigned pitch=4*w+pad;
    const size_t bytes=16ull*pitch*h+137, blocks=(size_t)w*h;
    unsigned char *src=malloc(16*blocks+1), *dest=malloc(bytes), *ref=malloc(bytes);
    assert(src && dest && ref);
    uint32_t x=0x19732026u;
    for (size_t i=0;i<16*blocks;i++) {
        x=x*1664525u+1013904223u;
        src[1+i]=x>>24;
        if (!(i%16)) {
            unsigned mode=(i/16)%8;
            src[i+1]=(src[i+1]&(0xfeu<<mode))|(1u<<mode);
        }
    }
    memset(ref,0x5a,bytes);
    Bc7Rows input={src+1,ref+65,w,pitch,0,h};
    bc7_decode_rows(&input);
    input.dst=dest+65;
    static const unsigned plan[]={1,2,3,3,2,1,3,1,2,2,1,3};
    for (unsigned i=0;i<(bench?12:6);i++) {
        budget=(!bench && i<2)?(int)i:-1;
        unsigned lanes=bench?plan[i]:3;
        memset(dest,0x5a,bytes);
        uint64_t start=ns(CLOCK_MONOTONIC),cpu=ns(CLOCK_PROCESS_CPUTIME_ID);
        unsigned used=bc7_run(&input,lanes);
        cpu=ns(CLOCK_PROCESS_CPUTIME_ID)-cpu;
        uint64_t duration=ns(CLOCK_MONOTONIC)-start;
        assert(!memcmp(ref,dest,bytes));
        unsigned want=(blocks<65536||h<lanes)?1:(!bench && i<2?1+i:lanes);
        assert(used==want);
        if (bench) printf("%u,%u,%u,%u,%llu,%llu\n",w,h,i,used,
                           (unsigned long long)duration,(unsigned long long)cpu);
    }
    if (bench && w==512) {
        uint64_t stack[8]={0};
        stack[5]=(uint64_t)input.dst;
        CPU before={0};
        before.rcx=w;before.rdx=h;before.r8=pitch;before.r9=(uintptr_t)input.src;
        before.rsp=(uintptr_t)stack;
        for (int i=0;i<6;i++) {
            CPU ctx=before,expected=before;
            expected.rsp+=8;
            uint64_t count=atomic_load(&ori_bc7_blocks);
            if (i==0)assert(unsetenv("ORI_PARALLEL_BC7")==0);
            else assert(setenv("ORI_PARALLEL_BC7",i==4?"0":"1",1)==0);
            if(i==5)assert(!atomic_flag_test_and_set(&decoding));
            budget=i==1?0:i==2?1:2;
            memset(dest,0x5a,bytes);
            ori_bc7(&ctx);
            assert(budget==((i==0||i>=4)?2:0) && atomic_load(&ori_bc7_blocks)==count+blocks);
            if(i==5)atomic_flag_clear(&decoding);
            assert(!memcmp(&ctx,&expected,sizeof ctx) && !memcmp(ref,dest,bytes));
        }
        assert(!fallback);
        stack[5]=before.r9;
        ori_bc7(&before);
        assert(fallback==1);
        budget=-1;
    }
    free(src);free(dest);free(ref);
}
static void *concurrent(void *unused) {
    check(257,257,7,0);
    return NULL;
}
int main(void){
    check(3,1,3,0);
    check(255,257,7,0);
    check(256,256,0,0);
    pthread_t t;
    assert(!pthread_create(&t,NULL,concurrent,NULL));
    check(273,269,1,0);
    assert(!pthread_join(t,NULL));
    puts("width_blocks,height_blocks,trial,lanes,elapsed_ns,cpu_ns");
    check(256,256,0,1);
    check(512,512,0,1);
    check(1024,1024,0,1);
    return 0;
}
