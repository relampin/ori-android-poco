// Windows-only adapter for the native scheduler fixture. A thread runs the
// consumer, and fibers stand in for swap_worker on the producer thread.
#pragma once
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <assert.h>
#include <time.h>
typedef SRWLOCK pthread_mutex_t;
typedef CONDITION_VARIABLE pthread_cond_t;
typedef HANDLE pthread_t;
#define PTHREAD_MUTEX_INITIALIZER SRWLOCK_INIT
#define PTHREAD_COND_INITIALIZER CONDITION_VARIABLE_INIT
#define pthread_mutex_lock AcquireSRWLockExclusive
#define pthread_mutex_unlock ReleaseSRWLockExclusive
#define pthread_cond_signal WakeConditionVariable
#define pthread_cond_wait(c,l) SleepConditionVariableSRW((c),(l),INFINITE,0)
#define pthread_setname_np(t,name) ((void)0)
#define gettid() GetCurrentThreadId()
#define sched_yield() SwitchToThread()
#define sched_getcpu() GetCurrentProcessorNumber()
#define CPU_SETSIZE 64
#define CLOCK_MONOTONIC 1
#define CLOCK_THREAD_CPUTIME_ID 2
#define REPORT(...) do {printf(__VA_ARGS__);puts("");}while(0)
static void *(*entry_fn)(void *);
static DWORD WINAPI entry_bridge(void *p){entry_fn(p);return 0;}
static int pthread_create(HANDLE *h,void *attr,void *(*fn)(void *),void *p){
    (void)attr;
    entry_fn=fn;
    *h=CreateThread(NULL,0,entry_bridge,p,0,NULL);
    return *h==NULL;
}
static int pthread_join(HANDLE h,void **unused){
    (void)unused;
    int error=WaitForSingleObject(h,5000)!=WAIT_OBJECT_0;
    CloseHandle(h);
    return error;
}
static uint64_t stamp(int id){
    if(id==CLOCK_MONOTONIC){
        LARGE_INTEGER f,t;
        QueryPerformanceFrequency(&f);QueryPerformanceCounter(&t);
        return (uint64_t)(t.QuadPart*(1e9/f.QuadPart));
    }
    FILETIME a,b,k,u;
    assert(GetThreadTimes(GetCurrentThread(),&a,&b,&k,&u));
    return 1+100ull*((((uint64_t)k.dwHighDateTime<<32)|k.dwLowDateTime)+
                  (((uint64_t)u.dwHighDateTime<<32)|u.dwLowDateTime));
}
