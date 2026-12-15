#pragma once
// Use the pinned framework for Win64 FH3 unwinding. Only dispatch to a
// translated handler if its precise native catch frame is still active.
#include <stdarg.h>
#include "rt.h"
#include <dlfcn.h>
#define abort() boot_stop(BAD_STATE,"invalid exception continuation",0,0)
#include "cxxeh.c"
#undef abort
extern const GModule gmod_unityplayer,gmod_gameassembly;
const GModule *rt_module_at(uint64_t pc){
    if(pc-gmod_gameassembly.base<gmod_gameassembly.size) return &gmod_gameassembly;
    if(pc-gmod_unityplayer.base<gmod_unityplayer.size) return &gmod_unityplayer;
    return NULL;
}
gfn rt_find_func(uint64_t pc){
    const GModule *m=rt_module_at(pc);
    const GFunc *fs=m?m->funcs:gfuncs;
    int lo=0,n=m?m->nfuncs:ngfuncs,hi=n;
    while(lo<hi){
        int mid=lo+(hi-lo)/2;
        if(fs[mid].addr<pc)lo=mid+1;else hi=mid;
    }
    return lo<n && fs[lo].addr==pc?fs[lo].fn:NULL;
}
#ifdef MANAGED_EH
#include <android/log.h>
#include "managed/cpu_cost.h"
extern unsigned graphics_presents,worker_switches;
static CpuCost cpu_cost;
static ThrowStart pending_throw;
#endif
void rt_log(const char *fmt,...){
    va_list args;
    va_start(args,fmt);
#ifdef MANAGED_EH
    // Log translated frame identifiers only, never user data or exception payloads.
    static uint64_t lines;
    if(!strncmp(fmt,"[eh] ",5) && !strstr(fmt,"%s")){
        ++lines;
        if(lines<=256 || strstr(fmt,"no live frame") || strstr(fmt,"no matching catch") || strstr(fmt,"not a translated function"))
            __android_log_vprint(ANDROID_LOG_INFO,"OriUnwind",fmt,args);
        else if(!(lines & (lines-1)))
            __android_log_print(ANDROID_LOG_INFO,"OriUnwind","[eh] lines=%lu",lines);
    }
#else
    vfprintf(stderr,fmt,args);
#endif
    va_end(args);
}
uint64_t guest_call(CPU *c,uint64_t addr,int nargs,const uint64_t *args){
    if(nargs<0 || nargs>3 || c->rsp<c->stack_lo+160 || c->rsp>c->stack_hi)
        boot_stop(BAD_STATE,"exception stack bounds",addr,nargs);
    CPU saved=*c;
    c->rsp=(c->rsp-96)&~15ull;
    PUSH(c,0);
    if(nargs>0) A0=args[0];
    if(nargs>1) A1=args[1];
    if(nargs>2) A2=args[2];
    call_ind_slow(c,addr);
    uint64_t result=c->rax;
    *c=saved;
    return result;
}
// All guest workers run cooperatively on the same host thread.
extern unsigned current_guest_worker(void);
enum { EH_WORKERS=65, EH_DEPTH=64 };
static EhSite sites[EH_WORKERS][EH_DEPTH];
static unsigned depths[EH_WORKERS];
unsigned caught_exceptions;
static void catch_frame(CPU *c,gfn body){
    unsigned id=current_guest_worker();
    if(!body || id>=EH_WORKERS || depths[id]>=EH_DEPTH)
        boot_stop(BAD_STATE,"missing exception frame",c->fn,id);
    unsigned slot=depths[id]++;
    EhSite *site=&sites[id][slot];
    site->rsp=c->rsp;
    if(!_setjmp(site->host)) body(c);
    else {
#ifdef MANAGED_EH
        cost_resume(&cpu_cost,&pending_throw,thread_clock_100ns(),worker_switches,graphics_presents);
#endif
        depths[id]=slot+1;
        caught_exceptions++;
        rt_log("[eh] resume at %lx\n",t_resume_at);
        rt_eh_resumed(c);
    }
    depths[id]=slot;
}
#ifdef FAST_PROBE
#define EH_FRAME(name) void name(CPU *c){catch_frame(c,(gfn)dlsym(RTLD_NEXT,#name));}
#else
#define EH_FRAME(name) extern void __real_##name(CPU *); void __wrap_##name(CPU *c){catch_frame(c,__real_##name);}
#endif
EH_FRAME(F_1627ac6c0)
EH_FRAME(F_1627a4f20)
EH_FRAME(F_1627a4020)
EH_FRAME(F_162791e30)
EH_FRAME(F_16226d8a0)
EH_FRAME(F_1647b2bf0)
EH_FRAME(F_1647b04a0)
EH_FRAME(F_1647afc90)
// Scene 2 raises a managed missing-library exception inside this translated frame.
// Only the original guest handler decides whether execution can resume.
EH_FRAME(F_1629bf610)
// A second managed catch seen in scene 2 after the unkeyed checksum calls.
EH_FRAME(F_163b6b440)
// Allow the existing parser to handle a non-JSON offline response.
EH_FRAME(F_1650ee1b0)
// The parser propagates InvalidDataException to its managed caller.
EH_FRAME(F_16357b4d0)
EH_FRAME(F_16383bf40)
EH_FRAME(F_1647dcbe0)
// Scene 5 can unwind through both the inner catch and its managed caller.
EH_FRAME(F_1634bb4c0)
EH_FRAME(F_162a412e0)
// Original managed handlers reached by the first scene 8 exception.
EH_FRAME(F_1628a0680)
EH_FRAME(F_16289fd80)
EH_FRAME(F_1651381c0)
// Preserve both original handlers encountered while leaving the prologue.
EH_FRAME(F_1624c5fe0)
EH_FRAME(F_1632ae9e0)
// PlatformMovement.OnCollisionGround owns a managed catch at the first
// landing in scene 8. Keep its frame live across calls into event code.
EH_FRAME(F_16316b210)
#undef EH_FRAME
#ifdef MANAGED_EH
static void count_catch(uint64_t pc,uint64_t beg,uint64_t method){
    extern char guest_debug[];
    extern unsigned graphics_presents;
    const char *const names[]={"NullReferenceException","DllNotFoundException",
        "EntryPointNotFoundException","FileNotFoundException","IOException",
        "TypeInitializationException","NotSupportedException","InvalidOperationException",
        "ArgumentException","IndexOutOfRangeException","InvalidDataException","UnauthorizedAccessException","Other"};
    static struct { uint64_t site,count; unsigned kind; } stats[48];
    if(!strncmp(guest_debug,"UnauthorizedAccessException ",28)){
        static unsigned denials;
        const char *dir=strstr(guest_debug,"C:\\Games\\");
        if(!dir)dir=strstr(guest_debug,"C:/Games/");
        const char *user=strstr(guest_debug,"C:\\Users\\Player\\");
        if(!user)user=strstr(guest_debug,"C:/Users/Player/");
        const char *rel=dir?dir+9:user?user+16:NULL;
        if(denials++<6){
            size_t n=rel?strcspn(rel,"'\"?\r\n"):0;
            if(!n || n>96 || n>strspn(rel,"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ ._-/\\"))n=0;
            __android_log_print(ANDROID_LOG_INFO,"OriProfile","exception=denied root=%s relative=%.*s",
                dir?"game":user?"profile":"unrecognized",(int)n,rel?rel:"");
        }
    }
    if(!strncmp(guest_debug,"DllNotFoundException ",21)){
        const char *dll=guest_debug+21;
        const char *prefix="Unable to load DLL '";
        if(!strncmp(dll,prefix,strlen(prefix)))dll+=strlen(prefix);
        size_t n=strspn(dll,"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-");
        static unsigned reported;
        if(n>=2 && n<=60 && (!dll[n] || dll[n]==39) && reported<8){
            __android_log_print(ANDROID_LOG_INFO,"OriUnwind","Missing library %.*s",(int)n,dll);
            reported++;
        }
    }
    unsigned kind=0;
    while(kind+1<sizeof names/sizeof *names){
        size_t n=strlen(names[kind]);
        if(!strncmp(names[kind],guest_debug,n) && guest_debug[n]==' ')break;
        kind++;
    }
    if(beg==0x16226d8a0ull && method){
        extern int guest_method_label(uint64_t,char*,char*);
        static struct { uint64_t method,hits;unsigned kind; } seen[48];
        for(unsigned j=0;j<48;j++){
            if(seen[j].method && (seen[j].method!=method || seen[j].kind!=kind))continue;
            seen[j].method=method;
            seen[j].kind=kind;
            uint64_t n=++seen[j].hits;
            if(n==1 || n==20 || n==500 || n==2000){
                char type[64],name[64];
                if(guest_method_label(method,type,name)){
                    const char *exception=names[kind];
                    char structured[64]={0};
                    size_t len=strspn(guest_debug,"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_");
                    if(len>9 && len<63 && !strncmp(guest_debug+len-9,"Exception",9)){
                        memcpy(structured,guest_debug,len);exception=structured;
                    }
                    __android_log_print(ANDROID_LOG_INFO,"OriUnwind","frame=%u managed=%s.%s type=%s hits=%lu",
                        graphics_presents,type,name,exception,n);
                }else if(n==1)__android_log_print(ANDROID_LOG_INFO,"OriUnwind","frame=%u managed=unresolved type=%s",graphics_presents,names[kind]);
            }
            break;
        }
    }
    for(unsigned i=0;i<sizeof stats/sizeof *stats;i++){
        if(stats[i].site && (stats[i].site!=pc || stats[i].kind!=kind)) continue;
        stats[i].site=pc;stats[i].kind=kind;
        uint64_t n=++stats[i].count;
        if(!(n&(n-1))) __android_log_print(ANDROID_LOG_INFO,"OriUnwind",
            "frame=%u catch=%lx site=%lx type=%s count=%lu",graphics_presents,beg,pc,names[kind],n);
        break;
    }
}
#endif
void probe_exception(CPU *c,uint64_t obj,uint64_t ti){
#ifdef MANAGED_EH
    // Measure through the native catch transfer, excluding resumed game code.
    pending_throw=(ThrowStart){thread_clock_100ns(),worker_switches,graphics_presents};
    // Only keep identifiers from validated unwind records, never stack data.
    struct {uint64_t function,pc;} path[24];
    unsigned used=0;
#endif
    Ctx x;
    memcpy(x.gpr,&c->rax,sizeof x.gpr);
    memcpy(x.xmm,c->xmm,sizeof x.xmm);
    x.pc=rd64(c->rsp);x.gpr[4]+=8;
    for(int i=0;i<80 && x.gpr[4]>=c->stack_lo && x.gpr[4]<=c->stack_hi-8;i++){
        uint64_t base=module_base(x.pc),beg,end,ui;
        if(!base)break;
        if(!find_rf(base,x.pc-1,&beg,&end,&ui)){
            x.pc=rd64(x.gpr[4]);x.gpr[4]+=8;continue;
        }
        uint64_t fi=fh3_funcinfo(base,ui),tb=0,ht=0,ct=0;
        int state=fi?fh3_state(base,fi,x.pc):-1;
#ifdef MANAGED_EH
        if(used<24){
            path[used].function=beg;
            path[used++].pc=x.pc;
        }
#endif
        rt_log("[eh] %d pc=%lx function=%lx state=%d\n",i,x.pc,beg,state);
        if(fi && fh3_match(base,fi,state,module_base(ti),ti,&tb,&ht,&ct)){
            uint64_t handler=base+rd32(ht+12);
#ifdef MANAGED_EH
            count_catch(x.pc,beg,x.gpr[3]);
            // Two distinct catches occur when confirming Skip Prologue. Retain
            // the first trace for each even after the generic log rate limit.
            static unsigned traced;
            unsigned bit=beg==0x1624c5fe0ull?1:beg==0x1632ae9e0ull?2:0;
            if(bit && !(traced&bit)){
                traced|=bit;
                for(unsigned k=0;k<used;k++)
                    __android_log_print(ANDROID_LOG_INFO,"OriUnwind",
                        "SkipTrace frame=%u catch=%lx index=%u depth=%d fn=%lx pc=%lx",
                        graphics_presents,beg,k,i+1,path[k].function,path[k].pc);
            }
#endif
            rt_log("[eh] caught at %lx handler=%lx translated=%d\n",beg,handler,!!rt_find_func(handler));
            Ctx caller=x;
            unsigned id=current_guest_worker();
            if(id>=EH_WORKERS || !rt_find_func(handler) || !vunwind(base,beg,ui,&caller))return;
            uint64_t want=caller.gpr[4]-8;
            for(unsigned n=depths[id];n;n--)if(sites[id][n-1].rsp==want){
                t_sites=sites[id];t_nsites=depths[id];t_capsites=EH_DEPTH;
                rt_cxx_throw(c,obj,ti);
                return;
            }
#ifdef MANAGED_EH
            // Show enclosing catch candidates on the terminal path only.
            // Probing does not execute them or change guest memory.
            for(unsigned j=0;j<20 && caller.gpr[4]>=c->stack_lo && caller.gpr[4]<=c->stack_hi-8;j++){
                uint64_t cb=module_base(caller.pc),cfun,ce,cu;
                if(!cb)break;
                if(!find_rf(cb,caller.pc-1,&cfun,&ce,&cu)){
                    caller.pc=rd64(caller.gpr[4]);caller.gpr[4]+=8;continue;
                }
                uint64_t info=fh3_funcinfo(cb,cu),te=0,handler_entry=0,ty=0;
                if(info && fh3_match(cb,info,fh3_state(cb,info,caller.pc),module_base(ti),ti,&te,&handler_entry,&ty))
                    __android_log_print(ANDROID_LOG_INFO,"OriUnwind","outer=%lx handler=%lx",cfun,cb+rd32(handler_entry+12));
                if(!vunwind(cb,cfun,cu,&caller))break;
            }
#endif
            rt_log("[eh] no live frame for function=%lx depth=%d handler=%lx\n",beg,depths[id],handler);
            return;
        }
        if(!vunwind(base,beg,ui,&x))break;
    }
    rt_log("[eh] no matching catch\n");
}
