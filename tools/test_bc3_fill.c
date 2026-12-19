// Private synthetic buffers only. Neither the game nor a GPU is required.
// The same artificial palette stands in for the guest color callback on
// both paths. This measures filling, not complete texture decompression.
#include "cpu.h"
#ifndef CHECK_ONLY
#include <stdio.h>
#include <time.h>
#else
void *memset(void *p,int value,size_t size) {
    volatile unsigned char *b=p;
    for (size_t i=0;i<size;i++) b[i]=value;
    return p;
}
void *memcpy(void *p,const void *src,size_t size) {
    volatile unsigned char *b=p;
    const volatile unsigned char *s=src;
    for (size_t i=0;i<size;i++) b[i]=s[i];
    return p;
}
#endif

static __attribute__((noinline)) void palette(CPU *c) {
    uint32_t seed = rd32(c->rcx);
    for (unsigned i=0;i<4;i++) wr32(c->rdx+4*i,seed ^ (i*0x51ae37d9u));
    c->rsp += 8;
}

void reference(CPU *c);

static __attribute__((noinline)) void fill(const unsigned char *src, unsigned char *dst,
                                         unsigned w, unsigned h, unsigned pitch, CPU *c) {
    uint32_t colors[4];
    for (unsigned by=0;by<h;by++) for (unsigned bx=0;bx<w;bx++,src+=16) {
        c->rcx=(uintptr_t)(src+8);
        c->rdx=(uintptr_t)colors;
        c->rsp-=8;
        palette(c);
        unsigned a=src[0], b=src[1];
        unsigned alpha[8]={a,b,0,0,0,0,0,255};
        if (a>b) {
            for (unsigned i=1;i<7;i++) alpha[i+1]=((7-i)*a+i*b+3)/7;
        } else {
            for (unsigned i=1;i<5;i++) alpha[i+1]=((5-i)*a+i*b+2)/5;
        }
        uint64_t bits;
        __builtin_memcpy(&bits,src,8);
        bits >>= 16;
        for (unsigned y=0;y<4;y++) {
            unsigned char *row=dst+(4*by+y)*pitch+16*bx;
            unsigned rgb=src[12+y];
            for (unsigned x=0;x<4;x++) {
                uint32_t pixel=(colors[rgb&3]&0xffffffu) | (alpha[bits&7]<<24);
                __builtin_memcpy(row+4*x,&pixel,4);
                bits >>= 3;
                rgb >>= 2;
            }
        }
    }
}

static void run(int fast, unsigned char *src, unsigned char *dst,
                unsigned w, unsigned h, unsigned stride) {
    uint64_t stack[128];
    CPU cpu={.rcx=1, .rdx=w, .r8=h, .r9=stride, .rsp=(uintptr_t)&stack[111]};
    stack[116]=(uintptr_t)src;
    stack[117]=(uintptr_t)dst;
    if (fast) fill(src,dst,w,h,4*stride,&cpu);
    else reference(&cpu);
}

enum { SIDE=512, GUARD=64 };
static unsigned char compressed[16*SIDE*SIDE+2*GUARD] __attribute__((aligned(64)));
static unsigned char a[64*SIDE*SIDE+2*GUARD] __attribute__((aligned(64)));
static unsigned char b[sizeof a] __attribute__((aligned(64)));

static unsigned check(unsigned w, unsigned h, unsigned pad, unsigned offset,
                      unsigned seed, int exhaustive) {
    unsigned stride=4*w+pad;
    unsigned end=offset+GUARD+16*stride*h;
    if (end>sizeof a || offset+16*w*h>sizeof compressed) return 1;
    for (unsigned i=0;i<16*w*h;i++) {
        seed=seed*1664525u+1013904223u;
        compressed[offset+i]=seed>>24;
    }
    if (exhaustive) {
        for (unsigned i=0;i<w*h;i++) {
            unsigned char *s=compressed+offset+16*i;
            s[0]=i;
            s[1]=i>>8;
            // Indices 0 through 7, twice, for every pair of alpha endpoints.
            for (unsigned j=0;j<6;j++) s[2+j]=0xfac688u>>(8*(j%3));
        }
    }
    for (unsigned i=0;i<end;i++) a[i]=b[i]=0xcd;
    run(0,compressed+offset,a+offset,w,h,stride);
    run(1,compressed+offset,b+offset,w,h,stride);
    for (unsigned i=0;i<end;i++) if (a[i]!=b[i]) return i+1;
    return 0;
}

unsigned smoke(void) {
    for (unsigned i=0;i<16;i++) {
        unsigned err=check(1+i%5,1+i%3,i%4,16+i,301+i,0);
        if (err) return (i<<16)|err;
    }
    return 0;
}

#ifndef CHECK_ONLY
static uint64_t ns(clockid_t id) {
    struct timespec t;
    if (clock_gettime(id,&t)) __builtin_trap();
    return (uint64_t)t.tv_sec*1000000000+t.tv_nsec;
}
int main(void) {
    unsigned err=smoke();
    if (!err) err=check(256,256,0,32,99,1);
    if (!err) err=check(SIDE,SIDE,0,32,77,0);
    if (err) { printf("mismatch=%u\n",err); return 1; }
    printf("smoke=16 endpoints=65536 pixels=equal\n");
    for (unsigned i=0;i<12;i++) {
        int fast=(i^(i>>1))&1;
        uint64_t t=ns(CLOCK_MONOTONIC),cpu=ns(CLOCK_THREAD_CPUTIME_ID);
        run(fast,compressed+32,(fast?b:a)+32,SIDE,SIDE,SIDE*4);
        cpu=ns(CLOCK_THREAD_CPUTIME_ID)-cpu;
        t=ns(CLOCK_MONOTONIC)-t;
        if (memcmp(a,b,sizeof a)) return 2;
        printf("%d %llu %llu\n",fast,(unsigned long long)t,(unsigned long long)cpu);
    }
}
#endif
