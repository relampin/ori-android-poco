#pragma once
// One cooperative owner, one reader. Only immutable, already mapped scene
// ranges may be submitted. A worker never sees a guest destination or cursor.
#include <pthread.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

enum { CACHE_SLOTS=3, CACHE_BYTES=512*1024, CACHE_MIN=16*1024 };
enum { CACHE_FREE, CACHE_QUEUED, CACHE_LOADING, CACHE_READY };
typedef struct {
    uintptr_t start;
    unsigned size, state;
} SceneSlice;
typedef struct {
    pthread_mutex_t lock;
    pthread_cond_t wake;
    pthread_t reader;
    unsigned char *data;
    SceneSlice slices[CACHE_SLOTS];
    unsigned queue[CACHE_SLOTS], head, count, victim, quit;
    // Owner-only counters. No synchronization or clock reads on the worker.
    uint64_t issued, issued_bytes, hits, served, missed, busy;
} SceneCache;
static SceneCache cache={.lock=PTHREAD_MUTEX_INITIALIZER,.wake=PTHREAD_COND_INITIALIZER};

static void *scene_reader(void *arg){
    (void)arg;
    pthread_setname_np(pthread_self(),"OriSceneRead");
    pthread_mutex_lock(&cache.lock);
    for(;;){
        while(!cache.quit && !cache.count)pthread_cond_wait(&cache.wake,&cache.lock);
        if(cache.quit)break;
        unsigned i=cache.queue[cache.head];
        cache.head=(cache.head+1)%CACHE_SLOTS;
        --cache.count;
        SceneSlice *s=cache.slices+i;
        s->state=CACHE_LOADING;
        pthread_mutex_unlock(&cache.lock);
        memcpy(cache.data+i*CACHE_BYTES,(const void *)s->start,s->size);
        pthread_mutex_lock(&cache.lock);
        s->state=CACHE_READY;
    }
    pthread_mutex_unlock(&cache.lock);
    return NULL;
}

static int scene_cache_start(void){
    if(cache.data)return 1;
    void *data=NULL;
    if(posix_memalign(&data,64,CACHE_SLOTS*CACHE_BYTES))return 0;
    cache.data=data;
    memset(cache.slices,0,sizeof cache.slices);
    cache.issued=cache.issued_bytes=cache.hits=cache.served=cache.missed=cache.busy=0;
    cache.quit=cache.head=cache.count=cache.victim=0;
    if(pthread_create(&cache.reader,NULL,scene_reader,NULL)){
        free(cache.data);
        cache.data=NULL;
        return 0;
    }
    return 1;
}

// lock held. Stay inside the logical subfile even when its last page is shared.
static void scene_offer(uintptr_t next, unsigned left, unsigned in_use){
    if(left<CACHE_MIN || next>UINTPTR_MAX-left)return;
    for(unsigned pass=0;pass<CACHE_SLOTS;pass++){
        unsigned i=0;
        for(;i<CACHE_SLOTS;i++){
            const SceneSlice *s=cache.slices+i;
            uintptr_t offset=next-s->start;
            if(s->state!=CACHE_FREE && offset<s->size){
                unsigned covered=s->size-(unsigned)offset;
                if(covered>CACHE_BYTES/2 || left<=covered || left-covered<CACHE_MIN)return;
                left-=covered;
                next+=covered;
                break;
            }
        }
        if(i==CACHE_SLOTS)break;
    }
    unsigned n=left<CACHE_BYTES?left:CACHE_BYTES;
    for(unsigned i=0;i<CACHE_SLOTS;i++){
        const SceneSlice *s=cache.slices+i;
        if(s->state!=CACHE_FREE && s->start-next<n)n=(unsigned)(s->start-next);
    }
    if(n<CACHE_MIN)return;
    for(unsigned k=0;k<CACHE_SLOTS;k++){
        unsigned i=(cache.victim+k)%CACHE_SLOTS;
        SceneSlice *s=cache.slices+i;
        if(i==in_use || (s->state!=CACHE_FREE && s->state!=CACHE_READY))continue;
        *s=(SceneSlice){next,n,CACHE_QUEUED};
        cache.victim=(i+1)%CACHE_SLOTS;
        cache.queue[(cache.head+cache.count)%CACHE_SLOTS]=i;
        ++cache.count;
        ++cache.issued;
        cache.issued_bytes+=n;
        pthread_cond_signal(&cache.wake);
        return;
    }
    ++cache.busy;
}

// Start the next read before copying the current range. Only the owner can
// recycle a READY slot, so the published prefix remains stable after unlock.
static void scene_copy(void *dst,const unsigned char *src,unsigned n,unsigned left){
    unsigned used=CACHE_SLOTS, prefix=0;
    const unsigned char *ready=NULL;
    if(cache.data && n>=CACHE_MIN){
        if(pthread_mutex_trylock(&cache.lock)==0){
            for(unsigned i=0;i<CACHE_SLOTS;i++){
                const SceneSlice *s=cache.slices+i;
                uintptr_t offset=(uintptr_t)src-s->start;
                if(s->state==CACHE_READY && offset<s->size){
                    used=i;
                    prefix=s->size-(unsigned)offset;
                    if(prefix>n)prefix=n;
                    ready=cache.data+i*CACHE_BYTES+offset;
                    break;
                }
            }
            scene_offer((uintptr_t)(src+n),left,used);
            pthread_mutex_unlock(&cache.lock);
        }else ++cache.busy;
        if(prefix){
            memcpy(dst,ready,prefix);
            cache.served+=prefix;
            ++cache.hits;
        }
        cache.missed+=n-prefix;
    }
    if(n>prefix)memcpy((unsigned char *)dst+prefix,src+prefix,n-prefix);
}

// Called by the owner after the last use and before any scene mapping is freed.
static void scene_cache_stop(void){
    if(!cache.data)return;
    pthread_mutex_lock(&cache.lock);
    cache.quit=1;
    cache.count=0;
    pthread_cond_signal(&cache.wake);
    pthread_mutex_unlock(&cache.lock);
    if(pthread_join(cache.reader,NULL))__builtin_trap();
    free(cache.data);
    cache.data=NULL;
}
