// Optional POCO test. The existing DXVK command-stream worker owns its
// registration. No guest pointers, context methods or buffers cross here.
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include <pthread.h>
#include <sched.h>
#include <stdint.h>
#include <time.h>
#include <unistd.h>

#define API __attribute__((visibility("default")))
static pthread_mutex_t guard=PTHREAD_MUTEX_INITIALIZER;
static pid_t cs,owner;
static clockid_t cs_clock;
static unsigned live,clock_ok,changed;
static cpu_set_t before_cs,graphics;

static int restore(void){
    if(!changed)return 1;
    cpu_set_t current;
    // Respect a later platform override instead of fighting the scheduler.
    if(cs && sched_getaffinity(cs,sizeof current,&current))return 0;
    if(cs && CPU_EQUAL(&current,&graphics) &&
       sched_setaffinity(cs,sizeof before_cs,&before_cs))return 0;
    changed=0;
    return !changed;
}

void ori_cs_register(int on){
    pthread_mutex_lock(&guard);
    if(on){
        if(++live==1 && !changed){
            cs=gettid();
            clock_ok=!pthread_getcpuclockid(pthread_self(),&cs_clock);
        }
    }else if(live){
        if(cs==gettid())cs=clock_ok=0;
        --live;
    }
    pthread_mutex_unlock(&guard);
}

static int plan(unsigned mode){
    cpu_set_t actual;
    if(mode==3){
        if(live!=1 || !cs || owner!=gettid())return 0;
        if(changed && (sched_getaffinity(cs,sizeof actual,&actual) ||
                       !CPU_EQUAL(&actual,&graphics)))return 0;
        return cs;
    }
    if(!restore())return 0;
    if(mode==2){ owner=0;return 1; }
    if(mode>1 || live!=1 || !cs || cs==gettid() || (owner && owner!=gettid()))return 0;
    owner=gettid();
    if(!mode)return cs;
    if(sched_getaffinity(cs,sizeof before_cs,&before_cs))return 0;
    // Intersect with the masks Android already allows. Only use this
    // layout on the tested 2311DRK48I. Never change priorities or cpusets.
    CPU_ZERO(&graphics);
    for(int i=4;i<=6;i++)if(CPU_ISSET(i,&before_cs))CPU_SET(i,&graphics);
    if(!CPU_COUNT(&graphics) || CPU_EQUAL(&before_cs,&graphics))return 0;
    if(sched_setaffinity(cs,sizeof graphics,&graphics))return 0;
    changed=1;
    if(sched_getaffinity(cs,sizeof actual,&actual) || !CPU_EQUAL(&graphics,&actual)){
        restore();
        return 0;
    }
    return cs;
}

// mode 0 = Android scheduling, 1 = CS on policy 4, 2 = end trial, 3 = verify.
API int ori_cs_plan(unsigned mode){
    pthread_mutex_lock(&guard);
    int result=plan(mode);
    pthread_mutex_unlock(&guard);
    return result;
}

API uint64_t ori_cs_time(unsigned expected){
    struct timespec now;
    pthread_mutex_lock(&guard);
    int ok=clock_ok && live==1 && cs==(pid_t)expected && owner==gettid() &&
           !clock_gettime(cs_clock,&now);
    pthread_mutex_unlock(&guard);
    return ok?1+(uint64_t)now.tv_sec*1000000000+now.tv_nsec:0;
}
