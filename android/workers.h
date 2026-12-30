#pragma once
// Run one translated thread at a time. Each has a private guest CPU, TEB,
// static and dynamic TLS and an AArch64 continuation. Yield only on waits.
enum { THREAD_BASE=0x2300, THREAD_LIMIT=64 };
static uint8_t thread_handles[THREAD_LIMIT];
typedef struct {
    uint64_t saved[24];  // x19..x30, d8..d15, sp, fpcr, fpsr, padding
    CPU cpu;
    uint64_t entry,arg,wait,frames[64];
    unsigned tid,finished,code,frame_count,started,suspended;
    int priority;
    unsigned affinity;
    char name[64];
    uint64_t wake,watch,deadline,completion,wait_until,condition,blocked_cs;
    unsigned interval,once,cancelled,callback,sequence,pending;
} Worker;
typedef struct {
    uint64_t slots[64];
    _Alignas(16) uint8_t teb[8192],unity[4096],assembly[4096];
    _Alignas(4096) uint8_t stack[1024*1024],guard[4096],native[2*1024*1024];
} WorkerSpace;
static Worker workers[MAX_WORKERS+1];
static WorkerSpace workspaces[MAX_WORKERS];
unsigned worker_count,worker_runs,worker_switches;
#if defined(POCO_SCENE) && defined(AK_OFFLINE)
#include "managed/worker_cost.h"
#include "managed/cpu_owner.h"
_Atomic unsigned long long ori_cpu_owner;
_Static_assert(MAX_WORKERS+1<=WORKER_SLOTS,"worker meter slot count");
static WorkerCost worker_meter;
WorkerSlice ori_worker_slice(unsigned frame,uint64_t now){
    static WorkerMark prev;
    return worker_slice(&worker_meter,&prev,frame,active_worker,now);
}
void ori_worker_frame(unsigned frame,int level,unsigned color,WorkerCostSink emit){
    worker_cost_frame(&worker_meter,frame,level,color,active_worker,guest_local.tid,thread_clock_100ns,emit);
}
#endif
static int thread_index(uint64_t id) {
    if(id==UINT64_MAX-1) return active_worker;
    if(id-THREAD_BASE<THREAD_LIMIT) return (int)thread_handles[id-THREAD_BASE]-1;
    return -1;
}
static int current_thread(uint64_t id) { return thread_index(id)==(int)active_worker; }
static int ready(uint64_t h,unsigned who) {
    if(h-THREAD_BASE<THREAD_LIMIT) {
        int id=thread_index(h);
        return id>=0 && workers[id].finished;
    }
    if(h-1>=EVENT_LIMIT || !events[h-1].live) return 0;
    BootEvent *e=events+h-1;
    return e->mutex ? (!e->depth || e->owner==who) : !!e->signaled;
}
// AAPCS64 preserved registers. Leave x18 (Android platform register) alone.
__attribute__((naked,noinline)) static void swap_worker(uint64_t *old,uint64_t *next) {
    __asm__ volatile(
        "stp x19,x20,[x0,#0]\n stp x21,x22,[x0,#16]\n"
        "stp x23,x24,[x0,#32]\n stp x25,x26,[x0,#48]\n"
        "stp x27,x28,[x0,#64]\n stp x29,x30,[x0,#80]\n"
        "stp d8,d9,[x0,#96]\n stp d10,d11,[x0,#112]\n"
        "stp d12,d13,[x0,#128]\n stp d14,d15,[x0,#144]\n"
        "mov x9,sp\n mrs x10,fpcr\n mrs x11,fpsr\n"
        "stp x9,x10,[x0,#160]\n str x11,[x0,#176]\n"
        "ldp x19,x20,[x1,#0]\n ldp x21,x22,[x1,#16]\n"
        "ldp x23,x24,[x1,#32]\n ldp x25,x26,[x1,#48]\n"
        "ldp x27,x28,[x1,#64]\n ldp x29,x30,[x1,#80]\n"
        "ldp d8,d9,[x1,#96]\n ldp d10,d11,[x1,#112]\n"
        "ldp d12,d13,[x1,#128]\n ldp d14,d15,[x1,#144]\n"
        "ldp x9,x10,[x1,#160]\n ldr x11,[x1,#176]\n"
        "mov sp,x9\n msr fpcr,x10\n msr fpsr,x11\n ret\n");
}
#include "audio_out.h"
#ifdef ORI_LOGIC_TRIAL
#include "managed/logic_trial.h"
#endif
#ifdef ORI_DUAL_TRIAL
// The scheduler remains the sole writer of CPU, TLS, errors and event state.
// A second thread only owns an indivisible native Draw, never guest memory.
static uint64_t dual_since,dual_wake;
static unsigned dual_once,dual_main_tid;
static inline void dual_signal(uint64_t event){
    if(!dual_mode || (active_worker!=0 && active_worker!=11) || worker_count<11)return;
    unsigned peer=11-active_worker;
    Worker *p=workers+peer;
    if(p->wait!=event || !event || p->suspended || p->finished || !ready(event,peer))return;
    DualStats *s=&dual_stats[active_worker==11];
    ++s->signals;
    if(!dual_wake)dual_wake=thread_clock_100ns();
}
static void dual_charge(unsigned id,Worker *old,int switched){
    uint64_t now=thread_clock_100ns();
    if(id==0 || id==11){
        DualStats *s=&dual_stats[id==11];
        if(now>=dual_since)s->ticks+=now-dual_since;
        if(dual_wake && now>=dual_wake)s->tail+=now-dual_wake;
        if(switched){
            ++s->switches;
            if(old->wait)++s->waits;
            else if(old->condition)++s->conditions;
            else if(old->blocked_cs)++s->locks;
            else ++s->yields;
        }
    }
    dual_since=now;
    dual_wake=0;
}
void ori_dual_frame(unsigned frame,int scene,unsigned color,unsigned rcpc){
    if(dual_mode)dual_charge(active_worker,workers+active_worker,0);
    dual_frame(frame,scene,color,rcpc,active_worker,guest_local.tid);
    if(dual_mode){
        dual_once=0;
        dual_main_tid=workers[0].tid;
        dual_since=thread_clock_100ns();
    }
}
static int dual_peer_ready(void){
    Worker *p=workers;
    return dual_wake && !dual_once && !sound_notifying && !wave.count &&
           !p->suspended && !p->finished && p->tid && p->tid==dual_main_tid &&
           !p->condition && !p->blocked_cs && !p->wake && p->wait &&
           p->wait<=EVENT_LIMIT && !events[p->wait-1].mutex && ready(p->wait,0);
}
#endif
// A directed transfer is only a scheduling preference. It must pass the
// same readiness checks as a normal switch, and never waits for a peer.
static int schedule_target(CPU *c,int may_wait,int target) {
    Worker *old=workers+active_worker;
    uint64_t earliest,now;
again:
    if(wave.count && !sound_notifying){
        sound_pump(c,0);
        if(old->wait && ready(old->wait,active_worker))return 1;
    }
    earliest=UINT64_MAX;now=host_ticks();
    if(wave.count && !sound_notifying)earliest=now+2000000ull;
    for(unsigned offset=1;offset<=worker_count;offset++) {
        unsigned id=(active_worker+offset)%(worker_count+1);
        if(target>=0 && id!=(unsigned)target)continue;
        Worker *next=workers+id;
        if(next->suspended || next->finished)continue;
        if(next->blocked_cs && rd32(next->blocked_cs+12))continue;
        if(next->wait && !ready(next->wait,id) && now<next->wait_until){
            if(next->wait_until<earliest) earliest=next->wait_until;
            continue;
        }
        if(next->callback && !next->started && !next->cancelled &&
            !ready(next->watch,id) && now<next->deadline){
            if(next->deadline<earliest) earliest=next->deadline;
            continue;
        }
        if(next->wake>now){
            if(next->wake<earliest) earliest=next->wake;
            continue;
        }
        // A healthy renderer can keep switching workers indefinitely.
        // Bound the interval without frame, shader or file progress instead.
        static unsigned last_progress,last_present,last_shaders,last_read;
        worker_switches++;
        if(!(worker_switches&127u)){
            if(graphics_presents!=last_present || graphics_shaders!=last_shaders || scene_total_read!=last_read){
                last_present=graphics_presents;
                last_shaders=graphics_shaders;
                last_read=scene_total_read;
                last_progress=worker_switches;
            }else if(worker_switches-last_progress>=16384)
                boot_stop(BAD_STATE,"no rendering or loading progress",c->fn,worker_switches);
        }
#ifdef ORI_DUAL_TRIAL
        if(__builtin_expect(dual_mode!=0,0)){
            dual_charge(active_worker,old,1);
            if(dual_mode==2){
                if(id==0 && active_worker==11)dual_enter_main();
                else dual_leave_main();
            }
        }
#endif
#ifdef ORI_SPLIT_TRIAL
        if(__builtin_expect(split_mode==2,0))split_switched(active_worker,id);
#endif
#if defined(POCO_SCENE) && defined(AK_OFFLINE)
        // Only a real handoff ends an interval. swap_worker returns much
        // later on a resumed stack, so do not charge anything on return.
        if(__builtin_expect(worker_meter.active,0))
            worker_cost_switch(&worker_meter,active_worker,old->tid,thread_clock_100ns);
        publish_cpu_owner(id,next->tid);
#endif
#ifdef ORI_LOGIC_TRIAL
        if(__builtin_expect(ori_stage_enabled,0)){
            unsigned reason=old->blocked_cs?Y_CRITICAL:old->condition?Y_CONDITION:
                old->wait?(old->wait<=EVENT_LIMIT && events[old->wait-1].mutex?Y_MUTEX:Y_EVENT):
                old->wake>now?Y_TIMER:Y_OTHER;
            ori_stage_handoff(active_worker,id,reason);
        }
        ori_logic_switch(id);
#endif
#ifdef ORI_APA
        // A marker denotes the start of a slice, not its duration.
        extern void ori_trace_switch(unsigned);
        ori_trace_switch(id);
#endif
        guest_switch_to(id);
        swap_worker(old->saved,next->saved);
        return 1;
    }
    // A zero-time yield leaves the caller runnable. No other worker is
    // ready, so resume the caller without sleeping on an unrelated timer.
    if(!may_wait)return 0;
    if(!old->suspended && old->wait && old->wait_until<earliest)earliest=old->wait_until;
    if(old->wake && !old->suspended && old->wake<earliest) earliest=old->wake;
    if(earliest!=UINT64_MAX){
        if(earliest>now){
#ifdef ORI_LOGIC_TRIAL
            uint64_t start=ori_stage_enabled?ori_stage_start():0;
#endif
            host_delay(earliest-now);
#ifdef ORI_LOGIC_TRIAL
            if(ori_stage_enabled)ori_stage_call(ST_IDLE,start,0,0,0);
#endif
        }
        if(!old->suspended && old->wake && old->wake<=host_ticks()) return 0;
        if(!old->suspended && old->wait && old->wait_until<=host_ticks()) return 0;
        goto again;
    }
    return 0;
}
static int schedule_worker(CPU *c,int may_wait){
    return schedule_target(c,may_wait,-1);
}
#ifdef ORI_SPLIT_TRIAL
void ori_split_frame(unsigned frame,int scene,unsigned color,unsigned rcpc){
    split_frame(frame,scene,color,rcpc,active_worker,guest_local.tid,workers[0].tid);
}
static int split_rendering(CPU *c){
    return active_worker==11 && c==&workers[11].cpu && guest_local.tid==split_owner;
}
// Yield from the producer only after the event was published, with the
// correct return value saved. wait_one remains the sole consumer of the token.
static void split_signal(CPU *c,uint64_t handle){
    if(active_worker || c!=&state.cpu || guest_local.tid!=split_main ||
       worker_count<11 || sound_notifying || wave.count ||
       handle-1>=EVENT_LIMIT || events[handle-1].mutex)return;
    Worker *r=workers+11;
    if(r->tid!=split_owner || r->wait!=handle || r->suspended || r->finished ||
       r->wake || r->blocked_cs || r->condition || !ready(handle,11))return;
    if(split_early() && !schedule_target(c,0,11))split_switched(0,0);
}
int split_main_runnable(void){
    Worker *m=workers;
    if(active_worker!=11 || !split_main || m->tid!=split_main || m->wake ||
       m->condition || m->blocked_cs || m->suspended || m->finished ||
       sound_notifying || wave.count)return 0;
    if(!m->wait)return 1;
    // Observe a published event without consuming it. wait_one is still
    // the only owner of the token. Never bypass a mutex or timeout.
    return m->wait<=EVENT_LIMIT && !events[m->wait-1].mutex &&
           ready(m->wait,0) ? 2 : 0;
}
static void split_return(CPU *c){
    if(!split_main_runnable() || !schedule_target(c,0,0))split_switched(11,11);
}
#endif
#ifdef ORI_DUAL_TRIAL
static int dual_draw(CPU *c,unsigned kind,unsigned slot,void *ctx,const uint64_t *args,unsigned *hr){
    if(active_worker!=0 && active_worker!=11)return 0;
    DualStats *s=&dual_stats[active_worker==11];
    ++s->draws;
    if(active_worker!=11 || c!=&workers[11].cpu || !dual_peer_ready())return 0;
    ++s->eligible;
    dual_once=1;
    if(dual_mode!=2)return 0;
    DualDraw draw={.kind=kind,.slot=slot,.context=ctx};
    // Even unused values in the ABI registers can contain guest pointers.
    unsigned argc=slot==12?3:slot==13?2:slot==20?5:4;
    for(unsigned i=1;i<=argc;i++)draw.args[i]=(uint32_t)args[i];
    if(!dual_submit(&draw,native_dx))return 0;
    // Only yield where a real signal has already made 0 runnable. Keep the
    // usual round-robin order. Fence at a third worker, the next DX entry,
    // or when 11 resumes. Nothing in the driver touches the saved CPU.
    schedule_worker(c,0);
    *hr=dual_result();
    return 1;
}
#endif
static int schedule(CPU *c){return schedule_worker(c,1);}
// Only the running worker can mutate a lock or a wait registration. Never
// publish a host address through the guest's zero-initialized condition word.
static void lock_section(CPU *c,uint64_t section){
    Worker *w=workers+active_worker;
    while(rd32(section+12) && rd64(section+16)!=guest_local.tid){
        w->blocked_cs=section;
        if(!schedule(c) && rd32(section+12))boot_stop(BAD_STATE,"critical section deadlock",c->fn,section);
        w->blocked_cs=0;
    }
    wr64(section+16,guest_local.tid);
    wr32(section+12,rd32(section+12)+1);
}
static void wake_condition(uint64_t cv,int all){
    if(!cv)return;
    uint64_t now=host_ticks();
    for(unsigned i=0;i<=worker_count;i++){
        Worker *w=workers+i;
        if(w->finished || w->condition!=cv || now>=w->wake)continue;
        w->condition=0;
        w->wake=0;
        if(!all)break;
    }
}
K(WakeConditionVariable){wake_condition(A0,0);}
K(WakeAllConditionVariable){wake_condition(A0,1);}
K(SleepConditionVariableCS){
    uint64_t cv=A0,section=A1;
    uint32_t ms=A2;
    Worker *w=workers+active_worker;
    if(!cv || !section || rd32(section+12)!=1 || rd64(section+16)!=guest_local.tid ||
       w->condition || w->wait || w->wake || w->blocked_cs){
        guest_local.last_error=87;RET(0);return;
    }
    w->condition=cv;
    w->wake=ms==UINT32_MAX?UINT64_MAX:host_ticks()+1000000ull*ms;
    wr32(section+12,0);
    wr64(section+16,0);
    while(w->condition && host_ticks()<w->wake){
        if(!schedule(c) && w->condition && w->wake==UINT64_MAX)
            boot_stop(BAD_STATE,"condition with no runnable worker",c->fn,cv);
    }
    unsigned signaled=!w->condition;
    w->condition=0;
    w->wake=0;
    lock_section(c,section);
    if(!signaled)guest_local.last_error=1460;
    RET(signaled);
}
// A worker that polls the clock while waiting for another worker must give
// the latter time to run. Limit this to busy polls in a single time slice.
static uint64_t poll_clock(CPU *c){
    static struct { unsigned changes,reads; uint64_t started; } slice[MAX_WORKERS+1];
    uint64_t now=host_ticks();
    unsigned id=active_worker;
    if(!id || c!=&workers[id].cpu || sound_notifying)return now;
    Worker *w=workers+id;
    if(w->wait || w->wake || w->suspended || w->finished)return now;
    if(slice[id].changes!=worker_switches || !slice[id].reads){
        slice[id].changes=worker_switches;
        slice[id].reads=1;
        slice[id].started=now;
        return now;
    }
    if(++slice[id].reads>=64 && now-slice[id].started>=2000000ull){
        slice[id].reads=0;
        // Already runnable. Never sleep waiting for an unrelated timer.
        w->wake=now;
        schedule(c);
        w->wake=0;
        now=host_ticks();
    }
    return now;
}
// Android clock_gettime/nanosleep already accept submillisecond intervals.
static unsigned timer_refs[1001];
void I_winmm_dll_timeBeginPeriod(CPU *c){
    unsigned ms=A0;
    if(!ms || ms>1000 || timer_refs[ms]==UINT32_MAX){RET(97);return;}
    timer_refs[ms]++;RET(0);
}
void I_winmm_dll_timeEndPeriod(CPU *c){
    unsigned ms=A0;
    if(!ms || ms>1000 || !timer_refs[ms]){RET(97);return;}
    timer_refs[ms]--;RET(0);
}
void I_winmm_dll_timeGetTime(CPU *c){RET((uint32_t)(host_ticks()/1000000));}
K(SleepEx) {
    Worker *w=workers+active_worker;
    unsigned ms=(uint32_t)A0;
    if(ms==0xffffffffu) boot_stop(BAD_STATE,"infinite SleepEx",c->fn,ms);
    if(ms) w->wake=host_ticks()+ms*1000000ull;
    schedule_worker(c,ms!=0);
    w->wake=0;
    RET(0);
}
K(Sleep) {I_kernel32_dll_SleepEx(c);}
K(SwitchToThread) {int changed=schedule_worker(c,0);RET(changed);}
// Terminate only the calling cooperative worker, never the Android process.
// An exited worker cannot run again, but its outstanding handles stay valid.
static _Noreturn void worker_exit(CPU *c,uint32_t code){
    Worker *w=workers+active_worker;
    if(!active_worker || c!=&w->cpu || w->callback)
        boot_stop(BAD_STATE,"unsupported thread exit context",c->fn,active_worker);
    w->code=code;
    w->finished=1;
    schedule(c);
    boot_stop(BAD_STATE,"worker exit with no runnable thread",c->fn,w->tid);
}
K(ExitThread){ worker_exit(c,(uint32_t)A0); }
K(FreeLibraryAndExitThread){
    uint32_t code=(uint32_t)A1;
    I_kernel32_dll_FreeLibrary(c);
    worker_exit(c,code);
}
static _Noreturn void worker_start(void) {
    Worker *w=workers+active_worker;
    w->started=1;
    worker_runs++;
    if(!w->callback) call_ind_slow(&w->cpu,w->entry);
    else {
        while(!w->cancelled){
            unsigned fired=ready(w->watch,active_worker);
            if(fired || host_ticks()>=w->deadline) {
                if(fired && w->watch-1<EVENT_LIMIT && !events[w->watch-1].manual)
                    events[w->watch-1].signaled--;
                CPU saved=w->cpu;
                unsigned token=w->sequence;
                if(w->callback>1){
                    w->cpu.rcx=0x5700+active_worker;
                    w->cpu.rdx=w->arg;
                    w->cpu.r8=0x5600+active_worker;
                    if(w->callback==4) {
                        w->cpu.r9=fired?0:258;
                        w->watch=0;
                    }
                    if(w->callback==3 && w->pending) w->pending--;
                } else {w->cpu.rcx=w->arg; w->cpu.rdx=!fired;}
                call_ind_slow(&w->cpu,w->entry);
                w->cpu=saved;
                if(w->once || w->cancelled) break;
                if(token==w->sequence) {
                    if(w->callback==3) w->deadline=w->pending?0:UINT64_MAX;
                    else w->deadline=w->interval==UINT32_MAX?UINT64_MAX:host_ticks()+1000000ull*w->interval;
                }
            }
            w->started=0;
            if(!schedule(&w->cpu) && !ready(w->watch,active_worker))
                boot_stop(BAD_STATE,"callback with no runnable thread",w->entry,w->watch);
            w->started=1;
        }
        if(w->completion-1<EVENT_LIMIT && events[w->completion-1].live) events[w->completion-1].signaled=1;
    }
    if(!w->callback)worker_exit(&w->cpu,(uint32_t)w->cpu.rax);
    w->code=(uint32_t)w->cpu.rax;
    w->finished=1;
    schedule(&w->cpu);
    boot_stop(BAD_STATE,"callback exit with no runnable thread",w->cpu.fn,w->tid);
}
// Virtual cores share one NUMA node, one package and processor group zero.
static void pool_api(CPU *c,unsigned id);
static void group_api(CPU *c,unsigned id){
    if(id>=27){pool_api(c,id-27);return;}
    // Concurrency Runtime resolves these exports as a group. UMS has no
    // provider here. Report ERROR_NOT_SUPPORTED on use, as in Windows 11.
    // No external process or OS thread handles are ever opened.
    if(id==25 || id==26) {
        unsigned extended=id==25;
        uint64_t dst=extended?A1:A0,length=extended?A2:A1;
        unsigned filter=extended?(unsigned)A0:65535;
        if(!length || (filter>4 && filter!=65535)){guest_local.last_error=87;RET(0);return;}
        unsigned sizes[5]={48,48,0,48,80},need=0;
        for(unsigned i=0;i<5;i++) if(sizes[i] && (filter==i || filter==65535) && (extended || i!=4))
            need+=(i==0?GUEST_CPUS:1)*(extended?sizes[i]:32);
        unsigned cap=rd32(length);wr32(length,need);
        if(need && (!dst || cap<need)){guest_local.last_error=122;RET(0);return;}
        if(need) memset(PTR(dst),0,need);
        for(unsigned i=0;i<5;i++){
            if(!sizes[i] || (filter!=65535 && filter!=i) || (!extended && i==4)) continue;
            if(!i) {
                for(unsigned core=0;core<GUEST_CPUS;core++){
                    if(extended){
                        wr32(dst+4,48);wr16(dst+30,1);wr64(dst+32,1ull<<core);dst+=48;
                    } else {wr64(dst,1ull<<core);dst+=32;}
                }
                continue;
            }
            if(!extended){wr64(dst,GUEST_MASK);wr32(dst+8,i);dst+=32;continue;}
            wr32(dst,i);wr32(dst+4,sizes[i]);
            if(i==4){
                wr16(dst+8,1);wr16(dst+10,1);
                wr8(dst+32,GUEST_CPUS);wr8(dst+33,GUEST_CPUS);wr64(dst+72,GUEST_MASK);
            } else {
                if(i==3)wr16(dst+30,1);
                wr64(dst+32,GUEST_MASK);
            }
            dst+=sizes[i];
        }
        RET(1);return;
    }
    if(id>=8){guest_local.last_error=50;RET(0);return;}
    if(id==2){ if(A0) wr32(A0,0); return; }
    if(id==3){RET(0);return;}
    if(id>=4){
        if((id==4 || id==6) && (uint16_t)A0!=0 && (uint16_t)A0!=65535) {
            guest_local.last_error=87;RET(0);return;
        }
        RET((id==4 || id==6)?GUEST_CPUS:1);return;
    }
    int index=thread_index(A0);
    if(index<0){guest_local.last_error=6;RET(0);return;}
    if(!A1 || (!id && (!rd64(A1) || rd64(A1)>GUEST_MASK || rd16(A1+8)!=0))){
        guest_local.last_error=87;RET(0);return;
    }
    uint64_t dst=id?A1:A2;
    unsigned mask=workers[index].affinity;
    if(!id)workers[index].affinity=rd64(A1);
    if(dst){wr64(dst,mask?mask:GUEST_MASK);wr64(dst+8,0);}
    RET(1);
}
K(GetCurrentProcessorNumber){RET(0);}
K(GetProcessAffinityMask){
    if(!A1 || !A2){guest_local.last_error=87;RET(0);return;}
    wr64(A1,GUEST_MASK);wr64(A2,GUEST_MASK);RET(1);
}
K(SetThreadAffinityMask){
    int i=thread_index(A0);
    if(i<0 || !A1 || A1>GUEST_MASK){guest_local.last_error=87;RET(0);return;}
    unsigned old=workers[i].affinity;
    workers[i].affinity=A1;
    RET(old?old:GUEST_MASK);
}
K(GetNumaHighestNodeNumber){if(A0)wr32(A0,0);RET(A0!=0);}
K(SuspendThread) {
    int i=thread_index(A0);
    if(i<0 || workers[i].finished) {guest_local.last_error=6;RET(0xffffffffu);return;}
    Worker *w=workers+i;
    if(w->suspended>=127) {guest_local.last_error=156;RET(0xffffffffu);return;}
    unsigned previous=w->suspended++;
    if(i==active_worker && !schedule(c)) boot_stop(BAD_STATE,"suspend with no runnable thread",c->fn,A0);
    RET(previous);
}
K(ResumeThread) {
    int i=thread_index(A0);
    if(i<0 || workers[i].finished) {guest_local.last_error=6;RET(0xffffffffu);return;}
    unsigned previous=workers[i].suspended;
    if(previous) workers[i].suspended--;
    RET(previous);
}
K(GetThreadContext) {
    int i=thread_index(A0);
    if(i<0 || workers[i].finished) {guest_local.last_error=6;RET(0);return;}
    if(!A1 || i==active_worker || !workers[i].suspended) {guest_local.last_error=87;RET(0);return;}
    CPU *t=i?&workers[i].cpu:&state.cpu;
    uint64_t out=A1;
    unsigned flags=rd32(out+48);
    if(flags&1) {
        wr16(out+56,0x33);wr16(out+66,0x2b);wr32(out+68,0x202);
        wr64(out+152,t->rsp);wr64(out+248,t->fn?t->fn:workers[i].entry);
    }
    if(flags&2) memcpy(PTR(out+120),&t->rax,128);
    if(flags&8) {
        wr32(out+52,t->mxcsr);wr32(out+280,t->mxcsr);
        memcpy(PTR(out+416),t->xmm,256);
    }
    RET(1);
}
// Mutex ownership is keyed by worker slot. Keep the slot reserved while a
// live mutex still names the exited owner, even after its thread handles close.
static int worker_owns_mutex(unsigned id){
    for(unsigned i=0;i<EVENT_LIMIT;i++){
        const BootEvent *e=events+i;
        if(e->live && e->mutex && e->depth && e->owner==id)return 1;
    }
    return 0;
}
// Callback registrations have separate lifetimes.
static unsigned worker_slot(void){
    if(worker_count<MAX_WORKERS)return worker_count+1;
    for(unsigned i=1;i<=worker_count;i++){
        if(i==active_worker || !workers[i].finished || workers[i].callback)continue;
        unsigned j=0;
        while(j<THREAD_LIMIT && thread_handles[j]!=i+1)j++;
        if(j==THREAD_LIMIT && !worker_owns_mutex(i))return i;
    }
    return 0;
}
static unsigned next_worker_tid;
extern void host_reset_worker(unsigned,void *,size_t,void *,size_t) __attribute__((weak));
K(CreateThread) {
    unsigned flags=(uint32_t)AN(4);
    if(A0 || (flags&~0x10004u) || A1>sizeof workspaces[0].stack || !A2)
        boot_stop(BAD_STATE,"thread parameters",c->fn,flags);
    unsigned slot=0;
    while(slot<THREAD_LIMIT && thread_handles[slot]) slot++;
    if(slot==THREAD_LIMIT) {guest_local.last_error=4; RET(0); return;}
    unsigned id=worker_slot();
    if(!id){guest_local.last_error=8;RET(0);return;}
    if(!worker_count)next_worker_tid=workers[0].tid=guest_local.tid;
    WorkerSpace *space=workspaces+id-1;
    Worker *w=workers+id;
    if(id>worker_count){
        if(host_pages(G(space->guard),4096,1)) boot_stop(BAD_STATE,"worker guard page",c->fn,0);
        worker_count=id;
    }else{
        // Never write across the inaccessible page between the two stacks.
        if(host_reset_worker)host_reset_worker(id,space->stack,sizeof space->stack,space->native,sizeof space->native);
        memset(space,0,offsetof(WorkerSpace,stack));
        memset(w,0,sizeof *w);
        memset(&apartments[id],0,sizeof apartments[id]);
    }
    CPU *t=&w->cpu;
    w->tid=++next_worker_tid;
    guest_init_slot(id,w->tid);
    w->entry=A2; w->arg=A3; w->suspended=(flags&4u)!=0;
    w->saved[11]=G(worker_start);
    w->saved[20]=G(space->native)+sizeof space->native;
    t->stack_lo=G(space->stack); t->stack_hi=t->stack_lo+sizeof space->stack;
    t->gsbase=G(space->teb); t->rsp=t->stack_hi-40; t->rcx=w->arg;
    t->fcw=0x37f; t->mxcsr=0x1f80;
    wr64(t->gsbase+8,t->stack_hi); wr64(t->gsbase+16,t->stack_lo);
    wr64(t->gsbase+0x30,t->gsbase); wr64(t->gsbase+0x40,state.host.pid);
    wr64(t->gsbase+0x48,w->tid); wr64(t->gsbase+0x60,G(state.peb));
    if(module) memcpy(space->unity,PTR(UNITY_TLS_START),UNITY_TLS_END-UNITY_TLS_START);
    if(assembly_entered) memcpy(space->assembly,PTR(ASSEMBLY_TLS_START),ASSEMBLY_TLS_END-ASSEMBLY_TLS_START);
    space->slots[1]=G(space->unity); space->slots[2]=G(space->assembly);
    wr64(t->gsbase+0x58,G(space->slots));
    thread_handles[slot]=id+1;
    if(AN(5)) wr32(AN(5),w->tid);
    RET(THREAD_BASE+slot);
}
static void pool_api(CPU *c,unsigned id){
    if(id==12){__atomic_thread_fence(__ATOMIC_SEQ_CST);RET(0);return;}
    if(id==0 || id==4 || id==8) {
        if(!A0 || A2){guest_local.last_error=87;RET(0);return;}
        CPU temp=*c;
        temp.rsp=(temp.rsp-96)&~15ull;
        temp.r8=A0;temp.r9=A1;temp.rcx=temp.rdx=0;
        wr64(temp.rsp+40,0);wr64(temp.rsp+48,0);
        I_kernel32_dll_CreateThread(&temp);
        if(!temp.rax){RET(0);return;}
        unsigned index=thread_index(temp.rax);
        thread_handles[temp.rax-THREAD_BASE]=0;
        Worker *w=workers+index;
        w->callback=2+id/4;
        w->deadline=UINT64_MAX;
        wr64(w->cpu.gsbase+0x48,w->tid);
        RET(0x5600+index);return;
    }
    if(A0-0x5600>worker_count || workers[A0-0x5600].callback!=2+id/4)
        boot_stop(BAD_STATE,"threadpool object",c->fn,A0);
    Worker *w=workers+(A0-0x5600);
    if(id==1 || id==9){
        if(id==9) w->watch=A1;
        uint64_t due_ptr=id==9?(A1?A2:0):A1;
        w->sequence++;
        w->interval=(id==1 && A2)?(uint32_t)A2:UINT32_MAX;
        w->deadline=UINT64_MAX;
        if(due_ptr) {
            uint64_t now=host_ticks(),due=rd64(due_ptr);
            uint64_t time=state.host.filetime+(now-state.host.ticks)/100;
            uint64_t delta=(int64_t)due<0?0ull-due:(due>time?due-time:0);
            if(delta<(UINT64_MAX-now)/100) w->deadline=now+delta*100;
        }
    } else if(id==5){
        w->sequence++;w->pending++;w->deadline=0;
    } else if(id==2 || id==7 || id==11) {
        if(A1 && id==7){w->pending=0;w->deadline=UINT64_MAX;}
        while((w->started || w->pending) && w!=workers+active_worker)
            if(!schedule(c)) boot_stop(BAD_STATE,"pool callback join",c->fn,A0);
    } else {
        w->cancelled=1;if(!w->started) w->finished=1;
    }
    RET(0);
}
K(RegisterWaitForSingleObject) {
    uint64_t h=A1, dst=A0;
    if(!dst || !A2 || (thread_index(h)<0 && (h-1>=EVENT_LIMIT || !events[h-1].live || events[h-1].mutex))) {
        guest_local.last_error=87;RET(0);return;
    }
    uint32_t ms=AN(4),flags=AN(5);
    CPU temp=*c;
    temp.rsp=(temp.rsp-96)&~15ull;
    temp.rcx=temp.rdx=0;
    wr64(temp.rsp+40,0);wr64(temp.rsp+48,0);
    I_kernel32_dll_CreateThread(&temp);
    if(!temp.rax){RET(0);return;}
    unsigned index=thread_index(temp.rax);
    thread_handles[temp.rax-THREAD_BASE]=0;
    Worker *w=workers+index;
    w->watch=h; w->callback=1; w->once=!!(flags&8); w->interval=ms;
    w->deadline=ms==UINT32_MAX?UINT64_MAX:host_ticks()+1000000ull*ms;
    wr64(dst,0x5400+index);RET(1);
}
static void cancel_watch(CPU *c,uint64_t done){
    unsigned index=A0-0x5400;
    if(A0-0x5400>worker_count || !workers[index].callback || workers[index].cancelled){
        guest_local.last_error=6;RET(0);return;
    }
    Worker *w=workers+index;w->cancelled=1;
    if(!w->started || w->finished){
        w->finished=1;
        if(done-1<EVENT_LIMIT && events[done-1].live) events[done-1].signaled=1;
    } else if(done==UINT64_MAX && index!=active_worker){
        while(!w->finished) if(!schedule(c)) boot_stop(BAD_STATE,"callback join",c->fn,index);
    } else {w->completion=done;guest_local.last_error=997;RET(0);return;}
    RET(1);
}
K(UnregisterWait) {cancel_watch(c,0);}
K(UnregisterWaitEx) {cancel_watch(c,A1);}
K(SetThreadPriority) {
    int id=thread_index(A0);
    if(id<0) { guest_local.last_error=6; RET(0); return; }
    workers[id].priority=(int32_t)A1;
    RET(1);
}
static void wait_one(CPU *c) {
    sound_pump(c,0);
    uint64_t handle=A0;
    unsigned timeout=(uint32_t)A1;
    if(current_thread(handle)) {
        if(timeout==0xffffffffu) boot_stop(BAD_STATE,"waiting on self",c->fn,handle);
        RET(258); return;
    }
    int thread=thread_index(handle);
    if(thread<0 && (handle-1>=EVENT_LIMIT || !events[handle-1].live)) {
        guest_local.last_error=6; RET(0xffffffffu); return;
    }
    uint64_t until=timeout==UINT32_MAX?UINT64_MAX:host_ticks()+timeout*1000000ull;
    while(!ready(handle,active_worker)) {
        if(!timeout || host_ticks()>=until) { RET(258); return; }
        Worker *w=workers+active_worker;
        w->wait=handle;w->wait_until=until;
        int resumed=schedule(c);
        w->wait=0;w->wait_until=0;
        if(!resumed) {
            if(timeout!=0xffffffffu) { RET(258); return; }
            boot_stop(BAD_STATE,"no runnable thread",c->fn,handle);
        }
    }
    if(thread<0) {
        BootEvent *e=events+handle-1;
        if(e->mutex) { e->owner=active_worker; e->depth++; }
        else if(!e->manual) e->signaled--;
    }
    RET(0);
}
