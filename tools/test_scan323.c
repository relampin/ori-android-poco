// Standalone ARM64 measurements on private arrays. Nothing in this harness
// is linked into the application. The process maps only its own test data.
#include <asm/hwcap.h>
#include <sys/auxv.h>
#include <sys/mman.h>
#include <stdio.h>
#include <time.h>
#include <string.h>
#include "cpu.h"

extern void ori_scan_base(CPU *);
extern void ori_wide_F_160896510(CPU *);
extern void ori_scan_batched(CPU *);
extern void ordered_miss(CPU *);
extern void private_miss(CPU *);
extern void ordered_peel(CPU *);
typedef void (*Scan)(CPU *);
static Scan const functions[]={ori_scan_base,ori_wide_F_160896510,ori_scan_batched,ordered_miss,private_miss,ordered_peel};
enum { MODES=sizeof functions/sizeof functions[0] };
static unsigned char array[4096*4+64] __attribute__((aligned(64)));
static unsigned char stack_space[512] __attribute__((aligned(64)));
static CPU state;
static uint64_t cpu_ns(void){
    struct timespec t;
    if(clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t))__builtin_trap();
    return t.tv_sec*1000000000ull+t.tv_nsec;
}
static void run(Scan fn,unsigned count,unsigned n,unsigned skew){
    for(unsigned i=0;i<count;i++){
        state.rcx=(uintptr_t)array+skew;
        state.rdx=0;
        state.rsp=(uintptr_t)stack_space+256;
        state.r8=n;
        state.r9=123;
        fn(&state);
    }
}
int main(void){
    if(!(getauxval(AT_HWCAP)&HWCAP_LRCPC))return 1;
    void *hint=(void*)0x161230000ull;
    if(mmap(hint,0x20000,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0)!=hint)return 2;
    for(unsigned i=0;i<4;i++){
        ((uint32_t*)0x16123c9a0ull)[i]=4;
        ((uint32_t*)0x16123ccd0ull)[i]=UINT32_MAX;
        ((uint32_t*)0x16124f9e0ull)[i]=i;
    }
    if(mprotect(hint,0x20000,PROT_READ))return 3;
    unsigned sizes[]={32,128,1024,4096};
    for(unsigned s=0;s<4;s++)for(int skew=0;skew<=4;skew+=4)for(int kind=0;kind<3;kind++){
        unsigned n=sizes[s],repeats=(kind==1?3000:150000/n+120);
        int hit=kind==0?-1:kind==1?0:(int)n-1;
        memset(array,0,sizeof array);
        uint32_t needle=123;
        if(hit>=0)memcpy(array+skew+4*hit,&needle,4);
        CPU expected;
        unsigned char scratch[sizeof stack_space];
        for(int m=0;m<MODES;m++){
            memset(&state,0,sizeof state);
            memset(stack_space,0xa5,sizeof stack_space);
            run(functions[m],1,n,skew);
            if(!m){
                memcpy(&expected,&state,sizeof state);
                memcpy(scratch,stack_space,sizeof stack_space);
            }else if(memcmp(&expected,&state,sizeof state)||memcmp(scratch,stack_space,sizeof scratch))return 4;
            run(functions[m],repeats,n,skew);
        }
        // Each implementation appears at each position in both directions.
        for(unsigned r=0;r<2*MODES;r++)for(unsigned j=0;j<MODES;j++){
            unsigned m=(r/2+(r%2?MODES-1-j:j))%MODES;
            uint64_t start=cpu_ns();
            run(functions[m],repeats,n,skew);
            uint64_t dt=cpu_ns()-start;
            printf("%u,%d,%d,%u,%u,%u,%llu\n",n,skew,hit,r,m,repeats,(unsigned long long)dt);
        }
    }
    return 0;
}
