// Run the port's actual Win64 API entry points with independent CPU states.
// No game objects, files or driver calls are used.
#define _GNU_SOURCE
#include <assert.h>
#include <pthread.h>
#include <sched.h>
#include <stdio.h>
#include <unistd.h>
#define ORI_CONTEXT_TEST
#include "android/boot.c"

static pthread_barrier_t gate;
static unsigned masks[12];
static void *exercise(void *arg){
    unsigned id=(uintptr_t)arg;
    CPU *c=id?&workers[id].cpu:&state.cpu;
    guest_switch_to(id);
    guest_local.last_error=200+id;
    for(unsigned n=0;n<512;n++){
        pthread_barrier_wait(&gate);
        I_kernel32_dll_GetCurrentThreadId(c);
        assert(c->rax==100+id);
        I_kernel32_dll_GetLastError(c);
        assert(c->rax==200+id);
        for(unsigned i=0;i<128;i++){
            c->rcx=i;c->rdx=1+i+128*n+1000000ull*id;
            I_kernel32_dll_TlsSetValue(c);
            assert(c->rax==1);
        }
        int core=sched_getcpu();
        if(core>=0 && core<32)masks[id]|=1u<<core;
        pthread_barrier_wait(&gate);
        for(unsigned i=0;i<128;i++){
            c->rcx=i;I_kernel32_dll_TlsGetValue(c);
            assert(c->rax==1+i+128*n+1000000ull*id);
        }
        c->rcx=128;I_kernel32_dll_TlsGetValue(c);
        assert(!c->rax);
        I_kernel32_dll_GetLastError(c);assert(c->rax==87);
        c->rcx=200+id;I_kernel32_dll_SetLastError(c);
    }
    return NULL;
}
int main(void){
    alarm(15);
    guest_init_slot(0,100);
    guest_init_slot(11,111);
    CPU *c=&state.cpu;
    for(int i=0;i<128;i++){I_kernel32_dll_TlsAlloc(c);assert(c->rax==i);}
    assert(!pthread_barrier_init(&gate,NULL,2));
    pthread_t t;
    assert(!pthread_create(&t,NULL,exercise,(void *)11));
    exercise(NULL);
    assert(!pthread_join(t,NULL));
    pthread_barrier_destroy(&gate);
    guest_init_slot(11,112);
    for(int i=0;i<128;i++)assert(!guest_slots[11].tls[i] && guest_slots[0].tls[i]);
    assert(guest_slots[11].tid==112 && !guest_slots[11].last_error && guest_slots[0].last_error==200);
    printf("slots=0,11 threads=2 checks=131072 recycle=ok cpus=%x,%x\n",masks[0],masks[11]);
}
