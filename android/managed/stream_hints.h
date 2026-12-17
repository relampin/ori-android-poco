#pragma once
// Included in surface.c only. One producer (the translated executor) and one
// consumer. Never access a guest destination, file cursor or D3D object here.
#include <pthread.h>
#include <stdatomic.h>
#include <sys/mman.h>
#include <unistd.h>
typedef struct { uintptr_t page; size_t size; } SceneHint;
enum { HINT_LIMIT=8, HINT_BYTES=512*1024 };
static struct {
    pthread_t thread;
    pthread_mutex_t lock;
    pthread_cond_t work;
    SceneHint ring[HINT_LIMIT];
    unsigned head,count,quit;
    _Atomic unsigned success,failed;
} hints={.lock=PTHREAD_MUTEX_INITIALIZER,.work=PTHREAD_COND_INITIALIZER};
static unsigned enqueued,dropped;
static size_t hint_page;
static uintptr_t previous_end;
static void *stream_reader(void *arg){
    (void)arg;
    pthread_setname_np(pthread_self(),"OriReadAhead");
    pthread_mutex_lock(&hints.lock);
    for(;;){
        while(!hints.count && !hints.quit)pthread_cond_wait(&hints.work,&hints.lock);
        if(hints.quit)break;
        SceneHint h=hints.ring[hints.head];
        hints.head=(hints.head+1)%HINT_LIMIT;
        --hints.count;
        pthread_mutex_unlock(&hints.lock);
        int rc=madvise((void *)h.page,h.size,MADV_WILLNEED);
        if(!rc)atomic_fetch_add(&hints.success,1);
        else atomic_fetch_add(&hints.failed,1);
        pthread_mutex_lock(&hints.lock);
    }
    pthread_mutex_unlock(&hints.lock);
    return NULL;
}
static int start_hints(void){
    if(hint_page)return 1;
    long page=sysconf(_SC_PAGESIZE);
    if(page!=4096 && page!=16384)return 0;
    previous_end=enqueued=dropped=0;
    hints.head=hints.count=hints.quit=0;
    hints.success=hints.failed=0;
    if(pthread_create(&hints.thread,NULL,stream_reader,NULL))return 0;
    hint_page=(size_t)page;
    return 1;
}
// Entire pages inside the remaining logical file only, including packed
// scenes which can start or end inside a larger mapping. Never wait for I/O.
static SceneHint hint_span(uintptr_t next,size_t left,size_t page){
    if(!page || left<page || next>UINTPTR_MAX-left)return (SceneHint){0};
    uintptr_t first=(next+page-1)&~(page-1),end=(next+left)&~(page-1);
    if(first>=end)return (SceneHint){0};
    return (SceneHint){first,end-first>HINT_BYTES?HINT_BYTES:end-first};
}
static void offer_hint(uintptr_t next,size_t left){
    SceneHint h=hint_span(next,left,hint_page);
    if(!h.size)return;
    if(h.page<previous_end && previous_end-h.page<=HINT_BYTES){
        if(previous_end-h.page>=HINT_BYTES/2 || h.page+h.size<=previous_end)return;
        h.size-=previous_end-h.page;
        h.page=previous_end;
    }
    if(pthread_mutex_trylock(&hints.lock)){dropped++;return;}
    if(hints.count<HINT_LIMIT){
        hints.ring[(hints.head+hints.count)%HINT_LIMIT]=h;
        ++hints.count;
        ++enqueued;
        previous_end=h.page+h.size;
        pthread_cond_signal(&hints.work);
    }else dropped++;
    pthread_mutex_unlock(&hints.lock);
}
// Called after the guest stops and before any scene munmap.
static void stop_hints(void){
    if(!hint_page)return;
    hint_page=0;
    pthread_mutex_lock(&hints.lock);
    hints.quit=1;
    pthread_cond_signal(&hints.work);
    pthread_mutex_unlock(&hints.lock);
    pthread_join(hints.thread,NULL);
}
