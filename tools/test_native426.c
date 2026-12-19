// Standalone synthetic caller benchmark. The mapped constants are dummy
// floats, not game assets. Never replace an existing process mapping.
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/auxv.h>
#include <asm/hwcap.h>
#include <time.h>
#include "cpu.h"
#include "managed/logic_trial.h"

unsigned ori_logic_active, ori_logic_fast;
LogicCounts ori_logic_counts;
PairCounts ori_pair_counts;
extern void F_160b0fb50(CPU *);
static unsigned char data[0x32000] __attribute__((aligned(64)));
static unsigned char expected[sizeof data];
static CPU initial;
static unsigned char args[0xb0];
static unsigned char *const buf=data+0x10000, *const stack=data+0x30000;
static void put(unsigned char *p,uint64_t x){memcpy(p,&x,8);}
static void init(int simple,int skew){
    memset(data,0,sizeof data);
    initial=(CPU){.rcx=(uintptr_t)(buf+0x8000),.rdx=1,.rsp=(uintptr_t)stack,
                  .r8=simple,.r9=(uintptr_t)(buf+0x4000)};
    for(int i=0x58;i<=0x68;i+=8)put(stack+i,(uintptr_t)(buf+0x1000+i*8+skew));
    put(stack+0x70,(uintptr_t)buf);
    put(stack+0x78,(uintptr_t)(buf+0x2000+skew));
    put(stack+0x80,(uintptr_t)(buf+0x3000));
    put(stack+0x88,(uintptr_t)(buf+0x9000));
    put(stack+0xa8,(uintptr_t)(buf+0x5000));
    put(stack+0x48,(uintptr_t)(buf+0x1000));
    put(stack+0x98,(uintptr_t)(buf+0x7000));
    put(stack+0xa0,(uintptr_t)(buf+0x7100));
    for(int i=0;i<8;i++)put(buf+0x8000+8*i,i);
    put(buf+0x4008,1);
    put(buf,(uintptr_t)(buf+0x6000+skew));
    memcpy(args,stack,sizeof args);
    for(int i=0;i<0x2600;i++)buf[0x1000+i]=(i*11+3)&127;
}
static uint64_t ns(void){
    struct timespec t;
    clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t);
    return t.tv_sec*1000000000ull+t.tv_nsec;
}
static void run(int native,int skew,int n){
    ori_logic_active=64u|(native?ORI_NATIVE_426:0);
    ori_pair_counts.ran=0;
    for(int j=0;j<n;j++){
        // Win64 caller stack slots are also used as local scratch.
        memcpy(stack,args,sizeof args);
        memcpy(data,&initial,sizeof initial);
        put(buf,(uintptr_t)(buf+0x6000+skew));
        F_160b0fb50((CPU*)data);
    }
}
int main(void){
    if(!(getauxval(AT_HWCAP)&HWCAP_LRCPC))return 1;
    void *addr=(void*)0x161220000ull;
    if(mmap(addr,0x20000,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0)!=addr)return 2;
    for(int i=0;i<0x8000;i++)((float*)addr)[i]=1.f;
    if(mprotect(addr,0x20000,PROT_READ))return 3;
    for(int path=0;path<2;path++)for(int skew=0;skew<2;skew++){
        for(int mode=0;mode<2;mode++){
            init(path,skew);
            run(mode,skew,1);
            if(ori_pair_counts.ran!=1u+mode)return 4;
            if(mode && memcmp(data,expected,sizeof data))return 5;
            memcpy(expected,data,sizeof data);
            run(mode,skew,5000);
        }
        for(int i=0;i<24;i++){
            int mode=(i%4==1 || i%4==2);
            uint64_t start=ns();
            run(mode,skew,10000);
            uint64_t dt=ns()-start;
            printf("%d,%d,%d,%d,%llu\n",path,skew,i,mode,(unsigned long long)dt);
        }
    }
    return 0;
}
