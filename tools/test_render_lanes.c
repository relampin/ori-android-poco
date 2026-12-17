// Synthetic workload only. Exercise the real registration, CPU clocks,
// ownership checks, disjoint scheduling and restoration on the phone.
#include "../android/dx/render_lanes.c"
#include <assert.h>
#include <stdio.h>
#include <stdatomic.h>

static atomic_int ready,halt;
static void *worker(void *unused){
    cpu_set_t old,now;
    assert(!sched_getaffinity(0,sizeof old,&old));
    ori_cs_register(1);
    atomic_store(&ready,1);
    while(!atomic_load(&halt)){}
    assert(!sched_getaffinity(0,sizeof now,&now) && CPU_EQUAL(&old,&now));
    ori_cs_register(0);
    return NULL;
}
int main(void){
    cpu_set_t old,now;
    assert(!sched_getaffinity(0,sizeof old,&old));
    assert(!ori_cs_plan(1));
    pthread_t t;
    assert(!pthread_create(&t,NULL,worker,NULL));
    while(!atomic_load(&ready))sched_yield();
    int id=ori_cs_plan(0);
    assert(id>0 && !ori_cs_time(id+1));
    for(int i=0;i<10;i++){
        assert(ori_cs_plan(1)==id);
        assert(ori_cs_plan(3)==id);
        uint64_t a=ori_cs_time(id);
        assert(a);
        usleep(2500);
        assert(ori_cs_time(id)>a && ori_cs_plan(3)==id);
        assert(ori_cs_plan(0)==id);
        assert(!sched_getaffinity(0,sizeof now,&now) && CPU_EQUAL(&old,&now));
    }
    assert(ori_cs_plan(1)==id && ori_cs_plan(2));
    assert(!sched_getaffinity(0,sizeof now,&now) && CPU_EQUAL(&old,&now));
    atomic_store(&halt,1);
    assert(!pthread_join(t,NULL));
    assert(!ori_cs_plan(1) && !ori_cs_time(id));
    puts("lanes=10 host=system cs=4-6 clock=ok restore=ok exit=ok");
}
