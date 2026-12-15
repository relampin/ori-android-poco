// Bounded parallel stage for the cooperative ARM64 runtime.
// The submitter owns the guest CPU, TLS and events until all helpers return.
#define _GNU_SOURCE 1
#include "native_jobs.h"
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <limits.h>

#ifndef ORI_SPAWN
#define ORI_SPAWN pthread_create
#endif

typedef struct {
    pthread_t thread;
    pthread_cond_t ready;
    unsigned requested;
} Helper;
typedef struct {
    OriKernel kernel;
    void *job;
    unsigned count,grain;
    _Atomic unsigned next;
} Batch;

// 'owner' serializes lifetime and submissions. A busy pool declines a second
// submission instead of blocking a caller that could itself be a worker.
static pthread_mutex_t owner=PTHREAD_MUTEX_INITIALIZER;
static pthread_mutex_t lock=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t done=PTHREAD_COND_INITIALIZER;
static Helper helpers[ORI_MAX_LANES-1];
static unsigned created,pending,quitting,participants,cpus;
static Batch batch;

static unsigned consume(void) {
    unsigned used=0;
    for(;;){
        unsigned first=atomic_fetch_add_explicit(&batch.next,batch.grain,memory_order_relaxed);
        if(first>=batch.count)break;
        unsigned end=first+batch.grain;
        batch.kernel(batch.job,first,end>batch.count?batch.count:end);
        used=1;
    }
    return used;
}
static unsigned current_bit(void){
    int cpu=sched_getcpu();
    return (unsigned)cpu<32 ? 1u<<cpu : 0;
}

static void *helper_main(void *p) {
    Helper *h=p;
    pthread_setname_np(pthread_self(),"OriNativeJob");
    pthread_mutex_lock(&lock);
    for(;;){
        while(!h->requested && !quitting)pthread_cond_wait(&h->ready,&lock);
        if(quitting)break;
        h->requested=0;
        pthread_mutex_unlock(&lock);
        unsigned used=consume();
        unsigned bit=used?current_bit():0;
        pthread_mutex_lock(&lock);
        participants+=used;
        cpus|=bit;
        if(!--pending)pthread_cond_signal(&done);
    }
    pthread_mutex_unlock(&lock);
    return NULL;
}

unsigned ori_jobs_start(unsigned limit){
    cpu_set_t allowed;
    if(limit>ORI_MAX_LANES)limit=ORI_MAX_LANES;
    if(sched_getaffinity(0,sizeof allowed,&allowed)==0){
        unsigned available=CPU_COUNT(&allowed);
        if(available<limit)limit=available;
    }else limit=1;
    pthread_mutex_lock(&owner);
    while(created+1<limit){
        Helper *h=&helpers[created];
        if(pthread_cond_init(&h->ready,NULL))break;
        h->requested=0;
        if(ORI_SPAWN(&h->thread,NULL,helper_main,h)){
            pthread_cond_destroy(&h->ready);
            break;
        }
        ++created;
    }
    unsigned lanes=created+1;
    pthread_mutex_unlock(&owner);
    return lanes;
}

OriRun ori_jobs_run(OriKernel kernel,void *job,unsigned count,unsigned grain,unsigned limit){
    // Bound the cursor, including one final claim per participant.
    if(!count || !kernel)return (OriRun){0};
    if(!grain || grain>UINT_MAX/(2*ORI_MAX_LANES+2) || count>UINT_MAX/2 ||
       limit<2 || count<=grain || pthread_mutex_trylock(&owner)){
        kernel(job,0,count);
        return (OriRun){1,1,current_bit()};
    }
    unsigned n=created+1;
    if(n>limit)n=limit;
    if(n>1+(count-1)/grain)n=1+(count-1)/grain;
    if(n<2){
        pthread_mutex_unlock(&owner);
        kernel(job,0,count);
        return (OriRun){1,1,current_bit()};
    }
    pthread_mutex_lock(&lock);
    batch.kernel=kernel;
    batch.job=job;
    batch.count=count;
    batch.grain=grain;
    atomic_store_explicit(&batch.next,0,memory_order_relaxed);
    participants=cpus=0;
    pending=n-1;
    for(unsigned i=0;i<n-1;i++){
        helpers[i].requested=1;
        pthread_cond_signal(&helpers[i].ready);
    }
    pthread_mutex_unlock(&lock);
    unsigned used=consume();
    unsigned bit=used?current_bit():0;
    pthread_mutex_lock(&lock);
    while(pending)pthread_cond_wait(&done,&lock);
    OriRun result={n,participants+used,cpus|bit};
    batch.job=NULL;
    batch.kernel=NULL;
    pthread_mutex_unlock(&lock);
    pthread_mutex_unlock(&owner);
    return result;
}

void ori_jobs_stop(void){
    pthread_mutex_lock(&owner);
    pthread_mutex_lock(&lock);
    quitting=1;
    for(unsigned i=0;i<created;i++)pthread_cond_signal(&helpers[i].ready);
    pthread_mutex_unlock(&lock);
    for(unsigned i=0;i<created;i++){
        if(pthread_join(helpers[i].thread,NULL))__builtin_trap();
        pthread_cond_destroy(&helpers[i].ready);
    }
    created=quitting=0;
    pthread_mutex_unlock(&owner);
}
