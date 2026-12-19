// Exercise the actual Android reader, play gate and BC7 pool on artificial data.
#define _GNU_SOURCE 1
#include <assert.h>
#include <stdio.h>
#include <unistd.h>
#include <sys/mman.h>
#define ORI_NATIVE_JOBS
#define ORI_BC7_THREADS
#include "managed/mobile_bc7.c"
#include "managed/resource_trial.h"

unsigned ori_texture_lanes,ori_texture_trial;
void F_160768840(CPU *cpu){(void)cpu;assert(0);}

static void ready(void){
    for(unsigned k=0;k<2000;k++){
        pthread_mutex_lock(&cache.lock);
        unsigned pending=0;
        for(unsigned i=0;i<CACHE_SLOTS;i++){
            unsigned state=cache.slices[i].state;
            pending+=state==CACHE_QUEUED || state==CACHE_LOADING;
        }
        pthread_mutex_unlock(&cache.lock);
        if(!pending)return;
        usleep(1000);
    }
    assert(0);
}

static void check_reader(unsigned char *data,unsigned bytes){
    unsigned char *dst=malloc(CACHE_BYTES*2+2);
    assert(dst);
    // The first range is unaligned. The second starts in the middle of a
    // published slice and extends past it, exercising the direct suffix.
    const unsigned char *src=data+13;
    assert(scene_cache_start() && scene_cache_start());
    scene_copy(dst,src,CACHE_MIN,bytes-13-CACHE_MIN);
    assert(!memcmp(dst,src,CACHE_MIN) && cache.issued==1);
    ready();
    src+=CACHE_MIN+91;
    scene_copy(dst,src,CACHE_BYTES+1,0);
    assert(cache.hits==1 && cache.served==CACHE_BYTES-91);
    assert(!memcmp(dst,src,CACHE_BYTES+1));
    // Force lock contention. A synchronous caller must never wait for I/O.
    pthread_mutex_lock(&cache.lock);
    scene_copy(dst,src,CACHE_MIN,2*CACHE_MIN);
    assert(cache.busy==1 && !memcmp(dst,src,CACHE_MIN));
    uint64_t issued=cache.issued;
    scene_offer(UINTPTR_MAX-31,CACHE_BYTES,CACHE_SLOTS);
    assert(cache.issued==issued);
    pthread_mutex_unlock(&cache.lock);
    scene_cache_stop();
    for(unsigned k=0;k<30;k++){
        assert(scene_cache_start());
        assert(!cache.issued && !cache.hits);
        unsigned last=CACHE_MIN+79;
        src=data+bytes-last-CACHE_MIN;
        scene_copy(dst,src,CACHE_MIN,last);
        ready();
        assert(cache.issued_bytes==last);
        scene_copy(dst,src+CACHE_MIN,last,0);
        assert(cache.served==last && !memcmp(dst,src+CACHE_MIN,last));
        for(unsigned i=1;i<=90;i++){
            unsigned n=1+(i*13901u)%(CACHE_BYTES+9);
            unsigned off=(k*88871u+i*32768u)%(bytes-n);
            dst[0]=0xcc;
            dst[n+1]=0xdd;
            scene_copy(dst+1,data+off,n,bytes-off-n);
            assert(dst[0]==0xcc && dst[n+1]==0xdd && !memcmp(dst+1,data+off,n));
        }
        scene_cache_stop();
        scene_cache_stop();
        assert(!cache.data);
    }
    free(dst);
}

int main(void){
    alarm(60);
    size_t size=4u<<20,page=sysconf(_SC_PAGESIZE);
    unsigned char *buf=mmap(NULL,size+page,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    assert(buf!=MAP_FAILED);
    for(unsigned i=0;i<size;i++)buf[i]=(unsigned char)((i*37u)^(i>>8)^(i>>18));
    assert(!mprotect(buf,size,PROT_READ) && !mprotect(buf+size,page,PROT_NONE));
    check_reader(buf,(unsigned)size);
    const char *modes[]={"base","read","bc7","both"};
    assert(!setenv("ORI_LOGIC","logicsteady",1) && !setenv("ORI_RESOURCES","both",1));
    assert(!setenv("ORI_STREAM_HINTS","1",1));
    resource_configure();
    assert(!resources.requested);
    unsetenv("ORI_STREAM_HINTS");
    // A padded pitch catches partition bugs that a contiguous image hides.
    unsigned pitch=2061,bytes=pitch*4*2048;
    unsigned char *ref=malloc(bytes), *pixels=malloc(bytes);
    assert(ref && pixels);
    memset(ref,0xab,bytes);
    Bc7Rows rows={buf,ref,512,pitch,0,512};
    bc7_decode_rows(&rows);
    for(unsigned pass=0;pass<8;pass++){
        unsigned mode=pass%4;
        assert(!setenv("ORI_RESOURCES",modes[mode],1));
        if(pass==4)assert(!setenv("ORI_RESOURCE_TIMING","1",1));
        resource_configure();
        resource_frame(120,301,1);
        resource_frame(240,299,0);
        assert(!cache.data && !ori_async_scene && !ori_texture_lanes);
        resource_frame(360,299,1);
        assert(resources.active && ori_async_scene==(mode&1));
        assert(ori_texture_trial==1+(pass>=4));
        assert(mode&2?ori_texture_lanes>1 && ori_texture_lanes<=8:!ori_texture_lanes);
        uint64_t stack[8]={0};
        stack[5]=(uintptr_t)pixels;
        CPU c={0};
        c.rcx=512;c.rdx=512;c.r8=pitch;c.r9=(uintptr_t)buf;c.rsp=(uintptr_t)stack;
        memset(pixels,0xab,bytes);
        ori_bc7(&c);
        assert(c.rsp==(uintptr_t)stack+8 && !memcmp(ref,pixels,bytes));
        printf("%s timing=%u lanes=%u pixels=equal\n",modes[mode],resources.timing,ori_texture_lanes);
        resource_frame(361,298,0);
        resource_frame(480,299,1);
        assert(!ori_async_scene && !ori_texture_lanes && !resources.active);
        resource_stop();
        assert(!cache.data);
    }
    free(ref);
    free(pixels);
    assert(!munmap(buf,size+page));
    puts("guard=ok contention=ok restarts=30 reads=2700 modes=8");
}
