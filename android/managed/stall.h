#pragma once
// Collect bounded samples from our own translated thread on a stationary frame.
// The signal handler only stores lock-free words. Symbolization is offline.
#include <signal.h>
#include <pthread.h>
#include <stdatomic.h>
#include <sys/ucontext.h>
#include <elf.h>
#include <errno.h>
_Static_assert(ATOMIC_LONG_LOCK_FREE==2 && ATOMIC_INT_LOCK_FREE==2,"AArch64 native words required");
static _Atomic unsigned stall_pending,stall_ready;
static _Atomic uintptr_t stall_pc,stall_lr;
static pthread_mutex_t stall_lock=PTHREAD_MUTEX_INITIALIZER;
static pthread_t stall_thread;
static int stall_armed;
static uintptr_t stall_base,stall_limit;
static struct sigaction previous_urgent;
#include "cpu_samples.h"
static void stall_handler(int sig,siginfo_t *info,void *opaque){
    if(cpu_timer_signal(info)){
        cpu_record_pc(((ucontext_t*)opaque)->uc_mcontext.pc);
        return;
    }
    if(!atomic_load_explicit(&stall_pending,memory_order_relaxed))return;
    ucontext_t *context=opaque;
    atomic_store_explicit(&stall_pc,context->uc_mcontext.pc,memory_order_relaxed);
    atomic_store_explicit(&stall_lr,context->uc_mcontext.regs[30],memory_order_relaxed);
    atomic_store_explicit(&stall_ready,1,memory_order_release);
}
static void stall_start(void){
    pthread_mutex_lock(&stall_lock);
    Dl_info self={0};
    if(!dladdr((void*)stall_start,&self) || !self.dli_fbase)goto done;
    stall_base=(uintptr_t)self.dli_fbase;
    const Elf64_Ehdr *eh=(const Elf64_Ehdr*)stall_base;
    const Elf64_Phdr *ph=(const Elf64_Phdr*)(stall_base+eh->e_phoff);
    for(unsigned i=0;i<eh->e_phnum;i++)
        if(ph[i].p_type==PT_LOAD && ph[i].p_vaddr+ph[i].p_memsz>stall_limit)
            stall_limit=ph[i].p_vaddr+ph[i].p_memsz;
    if(sigaction(SIGURG,NULL,&previous_urgent) || previous_urgent.sa_handler!=SIG_DFL)goto done;
    struct sigaction action={.sa_sigaction=stall_handler,.sa_flags=SA_SIGINFO|SA_RESTART};
    sigemptyset(&action.sa_mask);
    stall_thread=pthread_self();
    stall_armed=sigaction(SIGURG,&action,NULL)==0;
    if(stall_armed)cpu_samples_start();
done:
    pthread_mutex_unlock(&stall_lock);
}
static void stall_stop(void){
    pthread_mutex_lock(&stall_lock);
    cpu_samples_stop();
    if(stall_armed)sigaction(SIGURG,&previous_urgent,NULL);
    stall_armed=0;
    atomic_store(&stall_pending,0);
    pthread_mutex_unlock(&stall_lock);
}
static uintptr_t stall_relative(uintptr_t pc){
    return pc-stall_base<stall_limit?pc-stall_base:0;
}
extern uint64_t guest_progress_fn(unsigned *);
void stall_poll(unsigned frame){
    static unsigned last,attempts;
    static uint64_t since,previous;
    if(frame<4200 || pthread_mutex_trylock(&stall_lock))return;
    if(!stall_armed)goto done;
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC,&ts);
    uint64_t now=ts.tv_sec*1000ull+ts.tv_nsec/1000000;
    if(last!=frame){
        last=frame;since=now;attempts=0;
        atomic_store(&stall_pending,0);atomic_store(&stall_ready,0);
        goto done;
    }
    if(now-since<3000 || now-previous<500 || attempts>=24)goto done;
    previous=now;
    unsigned counters[3]={0};
    uint64_t fn=guest_progress_fn(counters);
    uintptr_t pc=0,lr=0;
    if(atomic_exchange(&stall_ready,0)){
        pc=stall_relative(atomic_load(&stall_pc));
        lr=stall_relative(atomic_load(&stall_lr));
    }
    atomic_store(&stall_pending,1);
    int rc=pthread_kill(stall_thread,SIGURG);
    ++attempts;
    __android_log_print(ANDROID_LOG_INFO,"OriUnwind",
        "stall frame=%u worker=%u total=%u switches=%u guest=%lx pc=%lx lr=%lx sample=%u rc=%d",
        frame,counters[0],counters[1],counters[2],fn,pc,lr,attempts,rc);
done:
    pthread_mutex_unlock(&stall_lock);
}
