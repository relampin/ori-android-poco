// Cooperative PE startup. Only verified inputs are accepted by the front ends.
// The mapped bytes are data only. All control flow stays in compiled ARM64 code.
#include "boot.h"
#include "rt.h"
#include "dispatch_cache.h"
#include "cp1252.h"

enum { MAX_WORKERS=40 };
#include "guest_local.h"

gfn *rt_fast_tab;
uint64_t rt_fast_lo, rt_fast_n;
static struct {
    CPU cpu;
    Platform host;
    uint8_t teb[8192], peb[4096];
    uint64_t next_tls, used;
    _Alignas(4096) uint8_t stack[1024*1024];
#ifdef LOAD_UNITY
    _Alignas(4096) uint8_t heap[1280*1024*1024];
#else
    _Alignas(4096) uint8_t heap[64*1024*1024];
#endif
} state;
static uint8_t *host_arena;
#define heap_base (host_arena ? host_arena : state.heap)
#define heap_limit (host_arena ? (4ull<<30) : sizeof state.heap)
extern uintptr_t host_heap(size_t) __attribute__((weak));
extern int host_clear_pages(uintptr_t,size_t) __attribute__((weak));
// Report the managed port's actual audio state through the game's own
// WwiseBootstrap option. ResetTracking then takes its offline return path.
#ifdef AK_OFFLINE
#define AUDIO_ARG "disableAudio=true"
static char cmd[] = "oriwotw.exe " AUDIO_ARG;
static uint16_t wcmd[] = u"oriwotw.exe " AUDIO_ARG;
static const uint16_t winmain_tail[] = u"" AUDIO_ARG;
#else
static char cmd[] = "oriwotw.exe";
static uint16_t wcmd[] = u"oriwotw.exe";
static const uint16_t winmain_tail[] = u"";
#endif
static uint16_t env[] = u"\0";
static const uint64_t api_base = 0x7ff000000000ull;
#ifdef LOAD_UNITY
#include "layout.h"
#define ASSEMBLY_EXPORTS
#include "assembly.h"
#include "unicode.h"
extern const GModule gmod_unityplayer;
extern const GModule gmod_gameassembly;
unsigned assembly_entered,assembly_attached,assembly_relocs,assembly_symbols;
unsigned internal_returns,runtime_started,runtime_returned,assembly_returns,runtime_result;
uint64_t assembly_fingerprint=14695981039346656037ull;
static _Alignas(16) unsigned char assembly_tls[4096];
static const GModule *module;
static DispatchRanges unity_ranges,assembly_ranges;
static unsigned unity_bounds[0x12200+1],assembly_bounds[0x32600+1];
unsigned init_started, init_finished, unity_entered;
unsigned indirect_returned, checkpoint_returned;
uint32_t engine_trace[131072];
static uint64_t tls_slots[64];
static _Alignas(16) unsigned char tls_data[4096];

static void attach_assembly(CPU *c) {
    const GModule *m=&gmod_gameassembly;
    if(assembly_entered) { RET(m->base); return; }
    if(!module || rd16(m->base)!=0x5a4d || ASSEMBLY_TLS_END-ASSEMBLY_TLS_START>sizeof assembly_tls)
        boot_stop(BAD_IMAGE,"GameAssembly",m->base,0);
    for(int i=0;i<m->nrelocs;i++) {
        uint64_t slot=m->relocs[i];
        if(slot-m->base>m->size-8) boot_stop(BAD_IMAGE,"assembly relocation",slot,i);
        wr64(slot,rd64(slot)+m->delta);
    }
    assembly_relocs=m->nrelocs;
    for(int i=0;i<m->nimports;i++)
        wr64(m->imports[i].slot,api_base+16ull*(ngimports+module->nimports+i));
    memcpy(assembly_tls,PTR(ASSEMBLY_TLS_START),ASSEMBLY_TLS_END-ASSEMBLY_TLS_START);
    tls_slots[2]=G(assembly_tls);
    wr32(ASSEMBLY_TLS_INDEX,2);
    CPU saved=*c;
    c->rsp=(c->rsp-0x80)&~15ull;
    PUSH(c,0);
    c->rcx=m->base; c->rdx=1; c->r8=0;
    dispatch_prepare(&assembly_ranges,assembly_bounds,sizeof assembly_bounds/sizeof *assembly_bounds,m->funcs,m->nfuncs);
    assembly_entered=1;
    call_ind_slow(c,m->entry);
    if(!(uint32_t)c->rax) boot_stop(BAD_STATE,"GameAssembly DllMain returned false",m->entry,0);
    *c=saved;
    assembly_attached=1;
    RET(m->base);
}

static void activate(CPU *c) {
    const GModule *m=&gmod_unityplayer;
    if(rd16(m->base)!=0x5a4d || UNITY_TLS_END-UNITY_TLS_START+UNITY_TLS_ZERO>sizeof tls_data)
        boot_stop(BAD_IMAGE,"UnityPlayer",m->base,0);
    for(int i=0;i<m->nrelocs;i++) {
        uint64_t at=m->relocs[i];
        if(at-m->base>m->size-8) boot_stop(BAD_IMAGE,"reloc",at,i);
        wr64(at,rd64(at)+m->delta);
    }
    for(int i=0;i<m->nimports;i++) wr64(m->imports[i].slot,api_base+16ull*(ngimports+i));
    memcpy(tls_data,PTR(UNITY_TLS_START),UNITY_TLS_END-UNITY_TLS_START);
    tls_slots[1]=G(tls_data);
    wr32(UNITY_TLS_INDEX,1);
    wr64(c->gsbase+0x58,G(tls_slots));
    dispatch_prepare(&unity_ranges,unity_bounds,sizeof unity_bounds/sizeof *unity_bounds,m->funcs,m->nfuncs);
    module=m;
    CPU saved=*c;
    c->rsp=(c->rsp-0x80)&~15ull;
    PUSH(c,0);
    c->rcx=m->base; c->rdx=1; c->r8=0;
    call_ind_slow(c,m->entry);
    if(!(uint32_t)c->rax) boot_stop(BAD_STATE,"DllMain returned false",m->entry,0);
    *c=saved;
    unity_entered=1;
    call_ind_slow(c,UNITY_ENTRY);
    boot_stop(EXIT_EARLY,"UnityMain returned",c->fn,c->rax);
}
#endif

uint64_t last_args[4];
void unimpl_import(CPU *c, const char *name) {
    last_args[0]=A0; last_args[1]=A1; last_args[2]=A2; last_args[3]=A3;
    boot_stop(UNKNOWN_API,name,c->fn,A0); }
void bad_insn(CPU *c, uint64_t a, const char *s) { boot_stop(BAD_OPCODE,s,a,c->fn); }
void bad_jump(CPU *c, uint64_t t, uint64_t from) { boot_stop(BAD_CALL,"jump",from,t); }
void missing_func(CPU *c,uint64_t t,uint64_t from) { boot_stop(BAD_CALL,"missing",from,t); }
void cpu_syscall_trap(CPU *c,uint64_t a) { boot_stop(BAD_OPCODE,"syscall",a,c->fn); }
double sse_round(CPU *c,double v) {
    // Select the guest rounding direction without changing Android's FPCR.
    double r;
    switch((c->mxcsr>>13)&3) {
        case 0: __asm__("frintn %d0, %d1" : "=w"(r) : "w"(v)); break;
        case 1: __asm__("frintm %d0, %d1" : "=w"(r) : "w"(v)); break;
        case 2: __asm__("frintp %d0, %d1" : "=w"(r) : "w"(v)); break;
        default: __asm__("frintz %d0, %d1" : "=w"(r) : "w"(v));
    }
    return r;
}
#if defined(LOAD_UNITY) && defined(POCO_SCENE)
enum { GUEST_CPUS=4 };
#else
enum { GUEST_CPUS=1 };
#endif
enum { GUEST_MASK=(1u<<GUEST_CPUS)-1 };
void cpu_cpuid(CPU *c) {
    // Baseline SSE2 guest. Do not select unimplemented AVX code paths.
    unsigned leaf = (uint32_t)c->rax;
    c->rax = c->rbx = c->rcx = c->rdx = 0;
    if (leaf == 0) {
        c->rax=1; c->rbx=0x756e6547; c->rdx=0x49656e69; c->rcx=0x6c65746e;
    } else if (leaf == 1) {
        c->rax=0x306a9; c->rbx=(GUEST_CPUS<<16)|0x800; c->rdx=0x07888111|(GUEST_CPUS>1?0x10000000:0);
    }
}
#ifdef LOAD_UNITY
#include "guest_dx.h"
#endif
#ifdef LOAD_UNITY
#define GROUP_BASE 0x7fc000000000ull
static const char *const group_names[]={
    "SetThreadGroupAffinity","GetThreadGroupAffinity","GetCurrentProcessorNumberEx",
    "GetCurrentProcessorNumber","GetActiveProcessorCount","GetActiveProcessorGroupCount",
    "GetMaximumProcessorCount","GetMaximumProcessorGroupCount",
    "CreateRemoteThreadEx","CreateUmsCompletionList","CreateUmsThreadContext",
    "DeleteProcThreadAttributeList","DeleteUmsCompletionList","DeleteUmsThreadContext",
    "DequeueUmsCompletionListItems","EnterUmsSchedulingMode","ExecuteUmsThread",
    "GetCurrentUmsThread","GetNextUmsListItem","GetUmsCompletionListEvent",
    "InitializeProcThreadAttributeList","QueryUmsThreadInformation","SetUmsThreadInformation",
    "UmsThreadYield","UpdateProcThreadAttribute","GetLogicalProcessorInformationEx","GetLogicalProcessorInformation",
    "CreateThreadpoolTimer","SetThreadpoolTimer","WaitForThreadpoolTimerCallbacks","CloseThreadpoolTimer",
    "CreateThreadpoolWork","SubmitThreadpoolWork","CloseThreadpoolWork","WaitForThreadpoolWorkCallbacks",
    "CreateThreadpoolWait","SetThreadpoolWait","CloseThreadpoolWait","WaitForThreadpoolWaitCallbacks",
    "FlushProcessWriteBuffers"
};
static void group_api(CPU *c,unsigned id);
#define ZONE_CALL 0x7fc000040000ull
static void zone_info(CPU *c,int dynamic);
static const char *const zone_api[]={"GetDynamicTimeZoneInformation","GetTimeZoneInformation",
    "GetDynamicTimeZoneInformationEffectiveYears","EnumDynamicTimeZoneInformation","GetTimeZoneInformationForYear"};
#define ADV_HANDLE 0x7fe000060000ull
#define GUEST_EVENT_BASE 0x7fc000020000ull
static const char *const guest_events[]={"RegisterTraceGuidsW","UnregisterTraceGuids","TraceEvent",
    "GetTraceLoggerHandle","GetTraceEnableLevel","GetTraceEnableFlags"};
// The virtual keyboard/touch overlay isn't an attached XInput controller.
// Resolve only the legacy controller APIs supported by this port.
#define INPUT_HANDLE 0x7fe000080000ull
#define INPUT_CALL 0x7fc000050000ull
_Static_assert(INPUT_CALL>=ZONE_CALL+16*(sizeof zone_api/sizeof *zone_api),"XInput and timezone call ranges must be separate");
static const char *const controller_calls[]={"XInputGetState","XInputSetState","XInputGetCapabilities"};
static int controller_library(uint64_t p,int wide){
    if(!p)return 0;
    const char *dll="xinput9_1_0.dll";
    for(unsigned i=0;i<18;i++){
        unsigned ch=wide?rd16(p+2*i):rd8(p+i);
        if(ch>='A' && ch<='Z')ch+='a'-'A';
        if(ch!=dll[i])return !ch && dll[i]=='.';
        if(!ch)return 1;
    }
    return 0;
}
#define AK_HANDLE 0x7fe000090000ull
#ifdef AK_OFFLINE
// WwiseEventSystem.FireAndForget normally posts a one-shot event. This
// build has no audio host. Return the same invalid playing ID (0) as the
// method's failed post path, without querying DefaultDevSoundHost.
// A translated call pushed one Win64 return address before entering here.
void __wrap_F_164712800(CPU *c) {
    c->rax=0;
    c->rsp+=8;
}
#define AK_CALL 0x7fc000060000ull
static const struct {const char *name;unsigned result;} ak_offline[]={
#include "ak_offline.inc"
};
enum { AK_COUNT=sizeof ak_offline/sizeof *ak_offline };
_Static_assert(AK_CALL>=INPUT_CALL+16*(sizeof controller_calls/sizeof *controller_calls) && AK_COUNT<4096,"Audio call range overlaps");
static int ak_library(uint64_t p,int wide){
    return p && (dx_equal(p,"aksoundengine",wide) || dx_equal(p,"aksoundengine.dll",wide));
}
#else
static int ak_library(uint64_t p,int wide){return 0;}
#endif
#define GRDK_HANDLE 0x7fe000070000ull
#define GRDK_QUERY 0x7fc000030000ull
extern void host_lookup(const char*,uint64_t,int) __attribute__((weak));
static int grdk_name(uint64_t p,int wide){
    if(!p)return 0;
    uint64_t start=p;
    for(unsigned i=0;i<300;i++,p+=wide?2:1){
        unsigned ch=wide?rd16(p):rd8(p);
        if(ch==47 || ch==92) start=p+(wide?2:1);
        if(!ch) return dx_equal(start,"grdkwrapper.dll",wide) || dx_equal(start,"grdkwrapper",wide);
    }
    return 0;
}
#define COMBASE_HANDLE 0x7fe000050000ull
#define RO_CALL 0x7fc000010000ull
void I_ole32_dll_CoInitializeEx(CPU *c);
void I_ole32_dll_CoUninitialize(CPU *c);
#endif
void call_ind_slow(CPU *c, uint64_t target) {
    const GFunc *funcs;
    int count,lo;
#ifdef LOAD_UNITY
    // Only the hash-checked code images can use the narrow search. Keep
    // imports and callback stubs on their original paths. All calls still
    // share initializer checks, wrappers and the return counters below.
    if(target<0x200000000ull && module){
        const GModule *image=0;
        const DispatchRanges *ranges=0;
        if(assembly_entered && target-gmod_gameassembly.base<gmod_gameassembly.size){
            image=&gmod_gameassembly;ranges=&assembly_ranges;
        }else if(target-module->base<module->size){
            image=module;ranges=&unity_ranges;
        }
        if(image){
            funcs=image->funcs;count=image->nfuncs;
            lo=dispatch_range_index(ranges,funcs,count,target);
            goto invoke_compiled;
        }
    }
    // The Android guest has no Windows event logging service.
    if(target-ZONE_CALL<16*(sizeof(zone_api)/sizeof(*zone_api)) && !(target&15)){
        uint64_t original=A0;
        switch((target-ZONE_CALL)/16){
            case 0:zone_info(c,1);break;
            case 1:zone_info(c,0);break;
            case 2:
                // No Windows registry history for the Android zone.
                RET((A0 && A1 && A2)?2:87);break;
            case 3:
                if(!A1)RET(87);
                else if((uint32_t)A0)RET(259);
                else {A0=A1;zone_info(c,1);RET(0);}
                break;
            case 4:
                if(!A2){guest_local.last_error=87;RET(0);}
                else if(A0 && A0<2020){guest_local.last_error=2;RET(0);}
                else {A0=A2;zone_info(c,0);RET(1);}
                break;
        }
        A0=original;
        c->rsp+=8;return;
    }
#ifdef AK_OFFLINE
    if(target-AK_CALL<AK_COUNT*16 && !(target&15)){
        c->rax=ak_offline[(target-AK_CALL)/16].result;
        c->rsp+=8;return;
    }
#endif
    if(target==GRDK_QUERY){
        // No Microsoft Gaming Runtime is available in this Android environment.
        c->rax=0;c->rsp+=8;return;
    }
    if(target-INPUT_CALL<sizeof controller_calls/sizeof *controller_calls*16 && !(target&15)){
        c->rax=(uint32_t)c->rcx<4?1167:87;
        c->rsp+=8;return;
    }
    if(target-GUEST_EVENT_BASE<sizeof(guest_events)/sizeof(*guest_events)*16 && !(target&15)){
        unsigned index=(target-GUEST_EVENT_BASE)/16;
        c->rax=index<3?50:index==3?UINT64_MAX:0;
        guest_local.last_error=50;
        c->rsp+=8;return;
    }
    if(target==RO_CALL || target==RO_CALL+16) {
        if(target==RO_CALL+16) I_ole32_dll_CoUninitialize(c);
        else if((unsigned)c->rcx>1) c->rax=0x80070057u;
        else {
            uint64_t v=c->rcx,d=c->rdx;
            c->rcx=0;c->rdx=(unsigned)v?0:2;
            I_ole32_dll_CoInitializeEx(c);
            c->rcx=v;c->rdx=d;
        }
        c->rsp+=8;return;
    }
    if(target-GROUP_BASE<sizeof(group_names)/sizeof(*group_names)*16 && !(target&15)){
        group_api(c,(target-GROUP_BASE)/16);c->rsp+=8;return;
    }
    if(target-DX_CALL_BASE<0x100000ull) {
        guest_graphics(c,target); c->rsp+=8;return;
    }
#endif
    uint64_t off = target - api_base;
    if (!(off & 15) && off/16 < (unsigned)ngimports) {
        gimports[off/16].fn(c);
        c->rsp += 8;
        return;
    }
    funcs=gfuncs;
    count=ngfuncs;
#ifdef LOAD_UNITY
    if(module && !(off & 15) && off/16 >= (unsigned)ngimports &&
       off/16-(unsigned)ngimports < (unsigned)module->nimports) {
        module->imports[off/16-ngimports].fn(c);
        c->rsp+=8;
        return;
    }
    if(module && target-module->base<module->size) {
        funcs=module->funcs;
        count=module->nfuncs;
    }
    if(assembly_entered) {
        const GModule *m=&gmod_gameassembly;
        uint64_t index=off/16-ngimports-module->nimports;
        if(!(off&15) && index<(unsigned)m->nimports) {
            m->imports[index].fn(c);
            c->rsp+=8;
            return;
        }
        if(target-m->base<m->size) {
            funcs=m->funcs;
            count=m->nfuncs;
        }
    }
#endif
    lo=dispatch_index(funcs,count,target);
#ifdef LOAD_UNITY
invoke_compiled:
#endif
    if (lo<count && funcs[lo].addr==target) {
#ifdef LOAD_UNITY
        int initializer=module && init_started<2977 && c->fn==0x16120a3e0ull &&
            target==rd64(0x161212088ull+8ull*init_started);
        if(initializer) init_started++;
        // These export addresses belong to the hash-pinned GameAssembly only.
        int runtime=target==0x162277850ull || target==0x162277880ull;
        if(runtime) runtime_started++;
        int engine_call=unity_entered && funcs==module->funcs && target!=UNITY_ENTRY;
#endif
        funcs[lo].fn(c);
#ifdef LOAD_UNITY
        if(initializer) init_finished++;
        if(funcs==gmod_gameassembly.funcs) {
            assembly_returns++;
            assembly_fingerprint=(assembly_fingerprint^(target-gmod_gameassembly.base))*1099511628211ull;
        }
        if(target==0x162277bb0ull) internal_returns++;
        if(runtime) { runtime_returned++; runtime_result=(uint32_t)c->rax!=0; }
        if(engine_call) {
            if(indirect_returned<131072)
                engine_trace[indirect_returned]=(uint32_t)(target-module->base);
            indirect_returned++;
            if(target==0x1601dd150ull) checkpoint_returned++;
        }
#endif
        return;
    }
#ifdef LOAD_UNITY
    extern uint32_t guest_callers[64];
    unsigned scanned=0;
    if(module) for(uint64_t sp=c->rsp;sp>=c->stack_lo && sp<c->stack_hi-7 && sp-c->rsp<4096 && scanned<40;sp+=8){
        uint64_t pc=rd64(sp);
        if((pc-module->base>=0x1000 && pc-module->base<0x1212000) ||
           (pc-gmod_gameassembly.base>=0x1000 && pc-gmod_gameassembly.base<0x3258000))
            guest_callers[scanned++]=(uint32_t)(pc-module->base);
    }
    guest_callers[scanned]=0;
    extern void trace_registers(CPU *) __attribute__((weak));
    if(trace_registers) trace_registers(c);
#endif
    boot_stop(BAD_CALL,"dispatch",c->fn,target);
}
#define K(name) void I_kernel32_dll_##name(CPU *c)
K(GetSystemTimeAsFileTime) {
    uint64_t now=state.host.filetime;
#ifdef LOAD_UNITY
    // Match the worker timers' 100 ns clock and preserve the boot-time anchor.
    now+=(host_ticks()-state.host.ticks)/100;
#endif
    wr64(A0,now);
}
K(GetCurrentProcessId) { RET(state.host.pid); }
K(GetCurrentThreadId) { RET(guest_local.tid); }
#ifdef LOAD_UNITY
K(QueryPerformanceFrequency) { wr64(A0,1000000000ull); RET(1); }
K(IsProcessorFeaturePresent) {
    // Match the legacy Win64 CPU model used by cpu_cpuid. Keep AVX and
    // extended SSE paths off until the translator supports those instructions.
    switch((uint32_t)A0) {
        case 2: case 3: case 6: case 8: case 9: case 10: case 12: RET(1); break;
        default: RET(0);
    }
}
K(GetLocalTime) { calendar_time(PTR(A0),1); }
static void zone_info(CPU *c,int dynamic){
    if(!A0){guest_local.last_error=87;RET(0xffffffffu);return;}
    static const uint16_t key[]=u"E. South America Standard Time";
    static const uint16_t daylight[]=u"E. South America Daylight Time";
    extern int local_bias(void) __attribute__((weak));
    int bias=local_bias?local_bias():180;
    memset(PTR(A0),0,dynamic?432:172);
    wr32(A0,bias);
    if(bias==180){
        memcpy(PTR(A0+4),key,sizeof key);
        memcpy(PTR(A0+88),daylight,sizeof daylight);
        if(dynamic)memcpy(PTR(A0+172),key,sizeof key);
    }
    // Current local UTC offset without a synthetic daylight transition.
    RET(0);
}
K(GetTimeZoneInformation){zone_info(c,0);}
K(GetDynamicTimeZoneInformation){zone_info(c,1);}
// The Unity runtime needs transient CryptoAPI handles for random bytes and checksums.
// No key containers, registry entries, certificates or persistent key material.
enum { RNG_SLOTS=64 };
static uint64_t rng_handles[RNG_SLOTS],rng_serial;
static void acquire_random_provider(CPU *c){
    if(!A0){guest_local.last_error=87;RET(0);return;}
    wr64(A0,0);
    unsigned flags=(uint32_t)AN(4),type=(uint32_t)A3;
    if((flags&~0x40u)!=0xf0000000u){guest_local.last_error=0x80090009u;RET(0);return;}
    if(A1 || A2 || (type!=22 && type!=1 && type!=24)){
        guest_local.last_error=0x80090014u;RET(0);return;
    }
    for(unsigned i=0;i<RNG_SLOTS;i++)if(!rng_handles[i]){
        uint64_t h=0x4352000000000000ull|((++rng_serial&0x3ffffffffffull)<<6)|i;
        rng_handles[i]=h;wr64(A0,h);RET(1);return;
    }
    guest_local.last_error=8;RET(0);
}
void I_advapi32_dll_CryptAcquireContextW(CPU *c){acquire_random_provider(c);}
void I_advapi32_dll_CryptAcquireContextA(CPU *c){acquire_random_provider(c);}
void I_advapi32_dll_CryptGenRandom(CPU *c){
    unsigned length=(uint32_t)A1;
    if(!A0 || rng_handles[A0&(RNG_SLOTS-1)]!=A0){guest_local.last_error=6;RET(0);return;}
    if(!A2 || length>1048576){guest_local.last_error=87;RET(0);return;}
    if(length)host_random(PTR(A2),length);
    RET(1);
}
#include "legacy_hash.h"
void I_advapi32_dll_CryptReleaseContext(CPU *c){
    unsigned index=A0&(RNG_SLOTS-1);
    if(!A0 || rng_handles[index]!=A0){guest_local.last_error=6;RET(0);return;}
    gh_release(A0);
    rng_handles[index]=0;
    if((uint32_t)A1){guest_local.last_error=0x80090009u;RET(0);return;}
    RET(1);
}
void I_bcrypt_dll_BCryptGenRandom(CPU *c) {
    if(A0 || (uint32_t)A3!=2 || !A1 || (uint32_t)A2>1048576) {
        RET(0xc000000du);
        return;
    }
    host_random(PTR(A1),(uint32_t)A2);
    RET(0);
}
K(GetSystemTime) { calendar_time(PTR(A0),0); }
static uint64_t poll_clock(CPU *c);
K(GetTickCount) { RET((uint32_t)(poll_clock(c)/1000000)); }
K(GetTickCount64) { RET(poll_clock(c)/1000000); }
K(QueryPerformanceCounter) { wr64(A0,host_ticks()); RET(1); }
#else
K(QueryPerformanceCounter) { wr64(A0,state.host.ticks); RET(1); }
#endif
K(GetLastError) { RET(guest_local.last_error); }
K(SetLastError) { guest_local.last_error=(uint32_t)A0; }
K(GetCommandLineA) { RET(G(cmd)); }
K(GetCommandLineW) { RET(G(wcmd)); }
#ifdef LOAD_UNITY
#include "environment.h"
#else
K(GetEnvironmentStringsW) { RET(G(env)); }
K(FreeEnvironmentStringsW) { RET(A0==G(env)); }
#endif
K(GetStartupInfoW) { memset(PTR(A0),0,104); wr32(A0,104); }
K(GetStartupInfoA) { I_kernel32_dll_GetStartupInfoW(c); }
#ifdef LOAD_UNITY
K(GlobalMemoryStatusEx) {
    if(!A0 || rd32(A0)!=64) { guest_local.last_error=87; RET(0); return; }
    // Reproducible POCO memory profile. Cap available RAM by the loader's
    // remaining data budget. No Windows swap file is provided.
    uint64_t total=7495244ull*1024;
    uint64_t available=heap_limit-state.used;
    if(available>640ull*1024*1024) available=640ull*1024*1024;
    uint64_t addressable=0x7fffffff0000ull-0x10000;
    wr32(A0+4,100-available*100/total);
    wr64(A0+8,total); wr64(A0+16,available);
    wr64(A0+24,total); wr64(A0+32,available);
    wr64(A0+40,addressable); wr64(A0+48,addressable-state.used);
    wr64(A0+56,0);
    RET(1);
}
K(GetSystemInfo) {
    // Win64 SYSTEM_INFO describes the logical processors exposed by cpu_cpuid.
    // Keep page size and allocation granularity in sync with VirtualAlloc.
    wr32(A0,9);
    wr32(A0+4,4096);
    wr64(A0+8,0x10000);
    wr64(A0+16,0x7ffffffeffffull);
    wr64(A0+24,GUEST_MASK);
    wr32(A0+32,GUEST_CPUS);
    wr32(A0+36,8664);
    wr32(A0+40,65536);
    wr16(A0+44,6);
    wr16(A0+46,0x3a09);
}
#endif
K(GetProcessHeap) { RET(G(heap_base)); }
#ifdef LOAD_UNITY
// Retain the Win64 allocation length and recycle aligned small blocks per size.
typedef struct { uint64_t address,size; } Block;
static Block *block(uint64_t p) {
    if(p<G(heap_base)+16 || p>=G(heap_base)+state.used || p%16) return NULL;
    Block *b=PTR(p-16);
    return b->address==p && b->size<=G(heap_base)+state.used-p ? b : NULL;
}
// In a free block only, the link and zero-fill status occupy the first 16
// payload bytes. The allocation header stays invalid until the block is reused.
typedef struct { Block *next; unsigned cleared; } FreeLink;
static Block *free_bins[4097], *large_free;
// Zero-length allocations still own one aligned slot. Only call with a
// verified block length or request bounded by the heap size.
static size_t block_capacity(size_t n) { return n ? (n+15)&~15ull : 16; }
static void release_block(Block *b) {
    size_t idx=block_capacity(b->size)/16;
    b->address=0;
    if(idx>=sizeof free_bins/sizeof free_bins[0]){
        FreeLink *link=(FreeLink *)(b+1);
        link->next=large_free;
        // Reuse matches the rounded capacity, including any tail padding.
        link->cleared=host_arena && host_clear_pages &&
            host_clear_pages(G(link+1),idx*16-sizeof *link);
        large_free=b;
        return;
    }
    b->size=G(free_bins[idx]);
    free_bins[idx]=b;
}
// Only HeapReAlloc supplies a nonzero prefix, copied immediately on return.
static uint64_t allocate_with_prefix(CPU *c,size_t n,size_t prefix) {
    if(!n) n=1;
    if(n<=65536) {
        size_t idx=(n+15)/16;
        Block *candidate=free_bins[idx];
        if(candidate){
            free_bins[idx]=PTR(candidate->size);
            candidate->address=G(candidate+1);
            candidate->size=n;
            memset((uint8_t *)(candidate+1)+prefix,0,n-prefix);
            return candidate->address;
        }
    }
    if(n>65536 && n<=heap_limit){
        for(Block **slot=&large_free;*slot;slot=&((FreeLink *)(*slot+1))->next){
            Block *candidate=*slot;
            if((candidate->size+15)/16!=(n+15)/16)continue;
            FreeLink *link=(FreeLink *)(candidate+1);
            *slot=link->next;
            candidate->address=G(candidate+1);
            candidate->size=n;
            size_t clear=link->cleared ? sizeof *link : n;
            if(clear>prefix)memset((uint8_t *)link+prefix,0,clear-prefix);
            return candidate->address;
        }
    }
    size_t left=heap_limit-state.used;
    if(left<16 || n>left-16) boot_stop(BAD_STATE,"boot heap capacity",c->fn,n);
    Block *b=(Block *)(heap_base+state.used);
    b->address=G(b+1);
    b->size=n;
    state.used+=16+block_capacity(n);
    return b->address;
}
static uint64_t allocate(CPU *c,size_t n) { return allocate_with_prefix(c,n,0); }
K(HeapAlloc) { RET(A0==G(heap_base)?allocate(c,A2):0); }
K(LocalAlloc) {
    if(A0&~0x40ull) { guest_local.last_error=87; RET(0); return; }
    RET(allocate(c,A1));
}
K(LocalFree) {
    Block *b=block(A0);
    if(!A0) { RET(0); return; }
    if(!b) { guest_local.last_error=6; RET(A0); return; }
    release_block(b);
    RET(0);
}
void I_shell32_dll_CommandLineToArgvW(CPU *c) {
    static const uint16_t fallback[]=u"C:\\Games\\oriwotw.exe";
    if(!A0 || !A1) { guest_local.last_error=87; RET(0); return; }
    const uint16_t *s=PTR(A0);
    if(!*s) s=fallback;
    unsigned len=0;
    while(len<32768 && s[len]) len++;
    if(len==32768) { guest_local.last_error=87; RET(0); return; }
    uint64_t *argv=PTR(allocate(c,(len+2)*8+(len+1)*2));
    uint16_t *out=(uint16_t *)(argv+len+2);
    unsigned argc=0;
    while(*s) {
        argv[argc++]=G(out);
        int quoted=0;
        while(*s && (quoted || (*s!=' ' && *s!='\t'))) {
            unsigned slash=0;
            while(*s=='\\') { slash++; s++; }
            unsigned copies=*s=='"'?slash/2:slash;
            for(unsigned k=0;k<copies;k++) *out++='\\';
            if(*s=='"') {
                if(slash&1) *out++='"';
                else quoted=!quoted;
                s++;
            } else if(*s && (quoted || (*s!=' ' && *s!='\t'))) *out++=*s++;
        }
        *out++=0;
        while(*s==' ' || *s=='\t') s++;
    }
    argv[argc]=0;
    wr32(A1,argc);
    RET(G(argv));
}
K(GlobalAlloc) { I_kernel32_dll_LocalAlloc(c); }
K(GlobalFree) { I_kernel32_dll_LocalFree(c); }
K(HeapSize) {
    Block *b=block(A2);
    RET(A0==G(heap_base) && b ? b->size : UINT64_MAX);
}
K(HeapFree) {
    Block *b=block(A2);
    if(A0!=G(heap_base) || !b) { RET(0); return; }
    release_block(b); RET(1);
}
K(HeapReAlloc) {
    Block *b=block(A2);
    if(A0!=G(heap_base) || !b) { RET(0); return; }
    size_t old=block_capacity(b->size);
    if(A3<=b->size) {
        size_t keep=block_capacity(A3);
        // Recycle large tails instead of permanently losing the old pages.
        if(old-keep>=sizeof(Block)+65536+16){
            Block *tail=PTR(A2+keep);
            tail->size=old-keep-sizeof(Block);
            release_block(tail);
        }
        b->size=A3; RET(A2); return;
    }
    size_t off=A2-G(heap_base);
    // Beyond the high-water mark the arena is untouched and zero-filled.
    // Extending the last block avoids a second live copy of the old payload.
    if(A3<=old || (off+old==state.used && A3<=heap_limit-off)){
        size_t limit=A3<old?A3:old;
        if(limit>b->size)memset(PTR(A2+b->size),0,limit-b->size);
        if(A3>old)state.used=off+block_capacity(A3);
        b->size=A3; RET(A2); return;
    }
    if(A1&16) { RET(0); return; }
    uint64_t p=allocate_with_prefix(c,A3,b->size);
    memcpy(PTR(p),PTR(A2),b->size);
    release_block(b); RET(p);
}
#else
K(HeapAlloc) {
    size_t n=A2 ? A2 : 1;
    if (A0 != G(heap_base) || n > heap_limit-state.used) { RET(0); return; }
    RET(G(heap_base)+state.used);
    state.used += (n+15)&~15ull;
}
K(HeapFree) { RET(A0==G(heap_base) && A2-G(heap_base) < state.used); }
#endif
K(InitializeCriticalSectionAndSpinCount) { memset(PTR(A0),0,40); wr32(A0+8,~0u); RET(1); }
K(InitializeCriticalSection) { I_kernel32_dll_InitializeCriticalSectionAndSpinCount(c); }
K(TryEnterCriticalSection) {
    unsigned depth=rd32(A0+12);
    if(depth && rd64(A0+16)!=guest_local.tid) { RET(0); return; }
    wr64(A0+16,guest_local.tid);
    wr32(A0+12,depth+1);
    RET(1);
}
#ifdef LOAD_UNITY
static void lock_section(CPU *c,uint64_t section);
#endif
K(EnterCriticalSection) {
#ifdef LOAD_UNITY
    lock_section(c,A0);
#else
    I_kernel32_dll_TryEnterCriticalSection(c);
    if(!c->rax) boot_stop(BAD_STATE,"critical section contention",c->fn,A0);
#endif
}
K(LeaveCriticalSection) {
    unsigned depth=rd32(A0+12);
    if(!depth || rd64(A0+16)!=guest_local.tid)
        boot_stop(BAD_STATE,"unowned critical section",c->fn,A0);
    wr32(A0+12,depth-1);
    if(depth==1) wr64(A0+16,0);
}
K(InitializeSListHead) { memset(PTR(A0),0,16); }
// Win64 HEADER16. The cooperative scheduler cannot yield during an update.
static void slist_update(CPU *c,uint64_t next,uint16_t depth) {
    if(next&15) boot_stop(BAD_STATE,"SList alignment",c->fn,next);
    wr64(A0,((rd64(A0)+0x10000ull)&~0xffffull)|depth);
    wr64(A0+8,next);
}
K(QueryDepthSList) { RET(rd16(A0)); }
K(InterlockedFlushSList) {
    uint64_t head=rd64(A0+8)&~15ull;
    if(head) slist_update(c,0,0);
    RET(head);
}
K(InterlockedPushEntrySList) {
    uint64_t head=rd64(A0+8)&~15ull;
    if(!A1 || (A1&15)) boot_stop(BAD_STATE,"SList entry",c->fn,A1);
    wr64(A1,head);
    slist_update(c,A1,rd16(A0)+1);
    RET(head);
}
K(InterlockedPopEntrySList) {
    uint64_t head=rd64(A0+8)&~15ull;
    if(head) slist_update(c,rd64(head),rd16(A0)-1);
    RET(head);
}
K(TlsAlloc) { RET(state.next_tls<128 ? state.next_tls++ : 0xffffffffu); }
K(TlsGetValue) { guest_local.last_error=A0<state.next_tls?0:87; RET(A0<state.next_tls?guest_local.tls[A0]:0); }
K(TlsSetValue) { if(A0<state.next_tls) guest_local.tls[A0]=A1; RET(A0<state.next_tls); }
#ifdef LOAD_UNITY
// Guest pipes have no connection to the host's shell or user files.
enum { PIPE_INPUT=0x4c00, PIPE_OUTPUT, PIPE_ERROR };
static uint16_t pipe_table[32]={PIPE_INPUT,PIPE_OUTPUT,PIPE_ERROR};
static unsigned pipe_type(uint64_t handle) {
    return handle-PIPE_INPUT<32 ? pipe_table[handle-PIPE_INPUT]:0;
}
static uint64_t stdio_handles[3]={PIPE_INPUT,PIPE_OUTPUT,PIPE_ERROR};
unsigned char console_tail[2048];
unsigned console_length;
K(GetStdHandle) {
    unsigned i=(unsigned)A0+10;
    if(i>0 && i<0xfffffffeu) {guest_local.last_error=87; RET(UINT64_MAX);return;}
    RET(stdio_handles[0u-i]);
}
K(SetStdHandle) {
    unsigned i=0u-((unsigned)A0+10);
    if(i>=3) {guest_local.last_error=87;RET(0);return;}
    stdio_handles[i]=A1;RET(1);
}
#else
K(GetStdHandle) { RET(0); }
#endif
K(GetACP) { RET(1252); }
K(GetOEMCP) { RET(437); }
#ifdef LOAD_UNITY
static const uint64_t kernel_handle=0x7fe000000000ull;
static const uint64_t user_handle=0x7fe000040000ull;
static const uint64_t shell_handle=0x7fe000010000ull;
static unsigned shell_refs;
static int is_module(uint64_t ptr,const char *s) {
    for(;*s;s++,ptr+=2) {
        uint16_t ch=rd16(ptr);
        if(ch>='A' && ch<='Z') ch+='a'-'A';
        if(ch!=(uint8_t)*s) return 0;
    }
    return !rd16(ptr);
}
static int assembly_name(uint64_t path) {
    return path && (is_module(path,"gameassembly.dll") || is_module(path,"gameassembly") ||
        is_module(path,"c:\\games\\gameassembly.dll") || is_module(path,"c:/games/gameassembly.dll"));
}
K(GetModuleHandleW);
K(GetModuleHandleA) {
    if(!A0){RET(gimage_base);return;}
    uint16_t path[260];
    for(unsigned i=0;i<260;i++) {
        path[i]=western[rd8(A0+i)].ch;
        if(!path[i]){
            uint64_t original=A0;
            c->rcx=G(path);I_kernel32_dll_GetModuleHandleW(c);c->rcx=original;
            return;
        }
    }
    guest_local.last_error=206;RET(0);
}
K(GetModuleHandleW) {
    if(!A0) { RET(gimage_base); return; }
    uint64_t dx=dx_module(A0,1);
    if(dx) { RET(dx);return; }
    if(is_module(A0,"api-ms-win-core-timezone-l1-1-0.dll")){RET(kernel_handle);return;}
    if(is_module(A0,"kernel32.dll") || is_module(A0,"kernel32")) { RET(kernel_handle); return; }
    if(ak_library(A0,1)){RET(AK_HANDLE);return;}
    if(controller_library(A0,1)){RET(INPUT_HANDLE);return;}
    if(grdk_name(A0,1)){RET(GRDK_HANDLE);return;}
    if(is_module(A0,"advapi32.dll")){RET(ADV_HANDLE);return;}
    if(is_module(A0,"combase.dll")){RET(COMBASE_HANDLE);return;}
    if(is_module(A0,"user32.dll") || is_module(A0,"user32")) {RET(user_handle);return;}
    if(is_module(A0,"shell32.dll") || is_module(A0,"shell32")) { RET(shell_handle); return; }
    if(module && is_module(A0,"unityplayer.dll")) { RET(module->base); return; }
    if(assembly_entered && assembly_name(A0)) { RET(gmod_gameassembly.base); return; }
    guest_local.last_error=126; RET(0);
}
// These translated images stay mapped for the lifetime of the process.
static uint64_t loaded_image(uint64_t pc){
    if(pc-gimage_base<gimage_size)return gimage_base;
    if(module && pc-module->base<module->size)return module->base;
    if(assembly_entered && pc-gmod_gameassembly.base<gmod_gameassembly.size)return gmod_gameassembly.base;
    return 0;
}
static unsigned image_refs[3];
static unsigned *image_ref(uint64_t h){
    if(h==gimage_base)return &image_refs[0];
    if(module && h==module->base)return &image_refs[1];
    if(assembly_entered && h==gmod_gameassembly.base)return &image_refs[2];
    return NULL;
}
K(GetModuleHandleExW){
    uint32_t flags=(uint32_t)A0;
    uint64_t address=A1,out=A2,h=0;
    if(!out || (flags&~7u) || (flags&3)==3 || ((flags&4) && !address)){
        guest_local.last_error=87;RET(0);return;
    }
    if(flags&4)h=loaded_image(address);
    else{
        CPU tmp=*c;
        tmp.rcx=address;
        I_kernel32_dll_GetModuleHandleW(&tmp);
        h=tmp.rax;
    }
    wr64(out,h);
    if(!h){guest_local.last_error=126;RET(0);return;}
    if(!(flags&2)){
        unsigned *count=image_ref(h);
        if(count && *count!=UINT32_MAX)(*count)++;
        if(h==shell_handle && shell_refs!=UINT32_MAX)shell_refs++;
    }
    RET(1);
}
char load_names[512];
unsigned load_len;
static void remember_library(uint64_t p) {
    if(host_lookup && p) host_lookup("library",p,1);
    if(!p || load_len>=sizeof(load_names)-1) return;
    if(load_len) load_names[load_len++]=' ';
    while(rd16(p) && load_len<sizeof(load_names)-1) {
        load_names[load_len++]=rd16(p)<128?rd16(p):'?';p+=2;
    }
    load_names[load_len]=0;
}
K(LoadLibraryW) {
    remember_library(A0);
    if(ak_library(A0,1)){RET(AK_HANDLE);return;}
    if(controller_library(A0,1)){RET(INPUT_HANDLE);return;}
    if(grdk_name(A0,1)){RET(GRDK_HANDLE);return;}
    if(assembly_name(A0)) { attach_assembly(c); return; }
    // Only expose existing ARM64 imports. Never load host code from guest paths.
    if(!A0) { guest_local.last_error=87; RET(0); return; }
    I_kernel32_dll_GetModuleHandleW(c);
    if(c->rax==ADV_HANDLE || c->rax==DX_D3D || c->rax==DX_GI) return;
    if(c->rax==shell_handle) shell_refs++;
    else if(c->rax!=kernel_handle && c->rax!=user_handle) { guest_local.last_error=126; RET(0); }
}
K(LoadLibraryA) {
    if(host_lookup && A0)host_lookup("library",A0,0);
    if(ak_library(A0,0)){RET(AK_HANDLE);return;}
    if(controller_library(A0,0)){RET(INPUT_HANDLE);return;}
    if(grdk_name(A0,0)){RET(GRDK_HANDLE);return;}
    uint64_t dx=dx_module(A0,0);
    if(dx) {RET(dx);return;}
    if(A0 && dx_equal(A0,"advapi32.dll",0)) {RET(ADV_HANDLE);return;}
    if(A0 && dx_equal(A0,"user32.dll",0)) {RET(user_handle);return;}
    if(A0 && dx_equal(A0,"api-ms-win-core-timezone-l1-1-0.dll",0)){RET(kernel_handle);return;}
    if(A0 && dx_equal(A0,"kernel32.dll",0)) {RET(kernel_handle);return;}
    guest_local.last_error=126; RET(0);
}
K(FreeLibrary) {
    unsigned *count=image_ref(A0);
    if(count && *count){(*count)--;RET(1);return;}
#ifdef AK_OFFLINE
    if(A0==AK_HANDLE){RET(1);return;}
#endif
    if(A0==INPUT_HANDLE || A0==GRDK_HANDLE || A0==ADV_HANDLE || A0==COMBASE_HANDLE || A0==DX_D3D || A0==DX_GI) {RET(1);return;}
    if(A0==shell_handle && shell_refs) { shell_refs--; RET(1); return; }
    if(A0==kernel_handle || A0==user_handle) { RET(1); return; }
    guest_local.last_error=6; RET(0);
}
static int import_match(const char *prefix,const char *import,const char *query) {
    while(*prefix) if(*import++!=*prefix++) return 0;
    while(*query && *query==*import) { query++; import++; }
    return !*query && !*import;
}
K(GetProcAddress) {
#ifdef AK_OFFLINE
    if(A0==AK_HANDLE){
        if(A1>65535){
            for(unsigned i=0;i<AK_COUNT;i++)if(import_match("",ak_offline[i].name,PTR(A1))){
                if(host_lookup)host_lookup("ak-offline",A1,0);
                RET(AK_CALL+16*i);return;
            }
            if(host_lookup)host_lookup("ak-missing",A1,0);
        }
        guest_local.last_error=127;RET(0);return;
    }
#endif
    if(A0==INPUT_HANDLE){
        if(A1>65535)for(unsigned i=0;i<sizeof controller_calls/sizeof *controller_calls;i++)
            if(import_match("",controller_calls[i],PTR(A1))){RET(INPUT_CALL+16*i);return;}
        guest_local.last_error=127;RET(0);return;
    }
    if(host_lookup && A0==ADV_HANDLE && A1>65535)host_lookup("advapi",A1,0);
    if(A0==GRDK_HANDLE && A1>65535 && import_match("","IsGRDKCompatible",PTR(A1))){
        RET(GRDK_QUERY);return;
    }
    if(A0==ADV_HANDLE && A1>65535){
        for(unsigned i=0;i<sizeof(guest_events)/sizeof(*guest_events);i++)
            if(import_match("",guest_events[i],PTR(A1))){RET(GUEST_EVENT_BASE+16*i);return;}
    }
    if(A0==COMBASE_HANDLE && A1>65535){
        if(import_match("","RoInitialize",PTR(A1))){RET(RO_CALL);return;}
        if(import_match("","RoUninitialize",PTR(A1))){RET(RO_CALL+16);return;}
    }
    if(A0==kernel_handle && A1>65535){
        if(host_lookup)host_lookup("kernel",A1,0);
        for(unsigned k=0;k<sizeof(zone_api)/sizeof(*zone_api);k++)
            if(import_match("",zone_api[k],PTR(A1))){RET(ZONE_CALL+16ull*k);return;}
        for(unsigned i=0;i<sizeof(group_names)/sizeof(*group_names);i++)
            if(import_match("",group_names[i],PTR(A1))){RET(GROUP_BASE+16*i);return;}
    }
    if(A0==DX_D3D || A0==DX_GI) {
        if(A1>65535) for(unsigned i=0;i<sizeof dx_calls/sizeof *dx_calls;i++)
            if(dx_calls[i].module==A0 && import_match("",dx_calls[i].name,PTR(A1))) {
                RET(DX_CALL_BASE+16*i);return;
            }
        guest_local.last_error=127;RET(0);return;
    }
    if(assembly_entered && A0==gmod_gameassembly.base && A1>65535) {
        for(unsigned i=0;i<sizeof managed_exports/sizeof managed_exports[0];i++) {
            if(import_match("",managed_exports[i].name,PTR(A1))) {
                assembly_symbols++;
                RET(managed_exports[i].addr); return;
            }
        }
    }
    if((A0==kernel_handle || A0==shell_handle || A0==user_handle || A0==ADV_HANDLE) && A1>65535) {
        const char *name=PTR(A1);
        const char *prefix=A0==ADV_HANDLE?"advapi32.dll!":A0==user_handle?"user32.dll!":A0==kernel_handle?"kernel32.dll!":"shell32.dll!";
        for(int i=0;i<ngimports;i++) if(import_match(prefix,gimports[i].name,name)) {
            RET(api_base+16ull*i); return;
        }
        if(module) for(int i=0;i<module->nimports;i++) if(import_match(prefix,module->imports[i].name,name)) {
            RET(api_base+16ull*(ngimports+i)); return;
        }
    }
    guest_local.last_error=127; RET(0);
}
#else
K(GetModuleHandleW) { RET(A0 ? 0 : gimage_base); }
#endif
K(LoadLibraryExW) {
#ifdef LOAD_UNITY
    remember_library(A0);
    if(ak_library(A0,1)){RET(AK_HANDLE);return;}
    if(controller_library(A0,1)){RET(INPUT_HANDLE);return;}
    if(grdk_name(A0,1)){RET(GRDK_HANDLE);return;}
    if(!A1 && A0 && is_module(A0,"api-ms-win-core-timezone-l1-1-0.dll")){RET(kernel_handle);return;}
    if(!A1 && A0 && is_module(A0,"advapi32.dll")){RET(ADV_HANDLE);return;}
    if(!A1 && A0 && is_module(A0,"combase.dll")){RET(COMBASE_HANDLE);return;}
    if(!A1 && assembly_name(A0)) { attach_assembly(c); return; }
#endif
    guest_local.last_error=126; RET(0);
}
K(IsDebuggerPresent) {RET(0);} // No Win32 debug port in the guest.
char guest_debug[1024];
uint32_t guest_callers[64];
K(OutputDebugStringA) {
    unsigned i=0;
    if(A0) while(i<sizeof guest_debug-1 && (guest_debug[i]=rd8(A0+i))) i++;
    guest_debug[i]=0;
}
K(UnhandledExceptionFilter) {
    if(A0 && rd64(A0)) {
        uint64_t ex=rd64(A0);
#ifdef LOAD_UNITY
        // Retain module offsets only, never user data from the stack.
        unsigned n=0;
        for(uint64_t p=c->rsp;p+8<=c->stack_hi && n<64;p+=8) {
            uint64_t v=rd64(p);
            if(module && v-module->base<0x1212000 && v>=module->base+0x1000) {
                extern uint32_t guest_callers[64];
                guest_callers[n++]=(uint32_t)(v-module->base);
            }
        }
#endif
        boot_stop(BAD_STATE,"unhandled exception",rd64(ex+16),rd32(ex));
    }
    RET(0);
}
K(SetUnhandledExceptionFilter) { static uint64_t old; uint64_t last=old; old=A0; RET(last); }
K(ExitProcess) { boot_stop(EXIT_EARLY,"ExitProcess",c->fn,A0); }

// The CRT removes the executable and leading space before calling WinMain.
// Require the exact configured UTF-16 tail, including the terminator.
static __attribute__((noinline)) int matches_winmain_tail(uint64_t arg) {
    if (!arg) return 0;
    for (size_t i=0; i<sizeof winmain_tail/sizeof *winmain_tail; ++i)
        if (rd16(arg+2*i)!=winmain_tail[i]) return 0;
    return 1;
}
void I_unityplayer_dll_UnityMain(CPU *c) {
    if (A0!=gimage_base || A1 || !matches_winmain_tail(A2) || c->rsp<c->stack_lo || c->rsp>=c->stack_hi)
        boot_stop(BAD_STATE,"WinMain arguments",A0,A2);
#ifdef LOAD_UNITY
    activate(c);
#else
    boot_stop(REACHED_UNITY,"UnityMain",c->fn,A0);
#endif
}

// Win64 PEB shared by the main TEB and every secondary TEB. All paths
// belong to the guest namespace. Never import Android process arguments.
static _Alignas(16) uint8_t process_parameters[0x440];
static uint16_t image_path[]=u"C:\\Games\\oriwotw.exe",start_directory[]=u"C:\\Games\\";
static void param_string(unsigned at,uint16_t *value,unsigned bytes){
    uint64_t desc=G(process_parameters)+at;
    wr16(desc,bytes-2);
    wr16(desc+2,bytes);
    wr64(desc+8,G(value));
}
uint64_t guest_process_block(void){
    uint64_t peb=G(state.peb),p=G(process_parameters);
    wr64(peb+0x10,gimage_base);
    wr64(peb+0x20,p);
    wr64(peb+0x30,G(heap_base));
    wr32(p,sizeof process_parameters);
    wr32(p+4,sizeof process_parameters);
    wr32(p+8,1); // pointers in the block are absolute
    param_string(0x38,start_directory,sizeof start_directory);
    param_string(0x60,image_path,sizeof image_path);
    param_string(0x70,wcmd,sizeof wcmd);
    wr64(p+0x80,G(env));
    return peb;
}
_Noreturn void boot_start(const unsigned char *raw,size_t size,const Platform *platform) {
    if (size!=IMAGE_BYTES || raw[0]!='M' || raw[1]!='Z' || rd32(G(raw)+60)>size-128)
        boot_stop(BAD_IMAGE,"DOS header",size,0);
    uint64_t pe=G(raw)+rd32(G(raw)+60);
    if (rd32(pe)!=0x4550 || rd16(pe+4)!=0x8664 || rd16(pe+24)!=0x20b ||
        rd64(pe+48)!=gimage_base || rd32(pe+80)!=gimage_size || gimage_base+rd32(pe+40)!=gentry)
        boot_stop(BAD_IMAGE,"PE header",size,0);
    state.host=*platform;
    guest_init_slot(0,platform->tid);
    guest_switch_to(0);
#ifdef LOAD_UNITY
    if(host_heap)host_arena=(uint8_t *)host_heap(4ull<<30);
#endif
    memcpy(PTR(gimage_base),raw,1024);
    for (int i=0;i<ngsections;i++) {
        GSection s=gsections[i];
        size_t n=s.fsize<s.vsize?s.fsize:s.vsize;
        if(s.fo>size || n>size-s.fo || s.va-gimage_base>=gimage_size || s.vsize>gimage_size-(s.va-gimage_base))
            boot_stop(BAD_IMAGE,"section",s.va,n);
        memcpy(PTR(s.va),raw+s.fo,n);
    }
    for(int i=0;i<ngimports;i++) wr64(gimports[i].slot,api_base+16ull*i);
    CPU *c=&state.cpu;
    c->stack_lo=G(state.stack); c->stack_hi=c->stack_lo+sizeof state.stack;
    c->rsp=c->stack_hi-40; c->gsbase=G(state.teb);
    c->fcw=0x37f; c->mxcsr=0x1f80;
    wr64(c->gsbase+8,c->stack_hi); wr64(c->gsbase+16,c->stack_lo);
    wr64(c->gsbase+0x30,c->gsbase); wr64(c->gsbase+0x60,guest_process_block());
    call_ind_slow(c,gentry);
    boot_stop(EXIT_EARLY,"entry returned",c->fn,c->rax);
}
K(IsValidCodePage) { RET(A0==1252 || A0==437 || A0==65001); }
K(GetCPInfo) {
    if(A0!=1252 && A0!=437 && A0!=0) { RET(0); return; }
    memset(PTR(A1),0,20); wr32(A1,1); wr8(A1+4,'?'); RET(1);
}
static int to_byte(uint16_t w) {
    if(w<128 || (w>=160 && w<256)) return w;
    for(int i=128;i<160;i++) if(western[i].ch==w) return i;
    return -1;
}
static void convert(CPU *c, int wide) {
#ifdef LOAD_UNITY
    if(A0==65001) {
        uint64_t dst=AN(4);
        int n=(int)A3,cap=(int)AN(5);
        if(n==-1) { n=1; while(wide?rd16(A2+2ull*(n-1)):rd8(A2+n-1)) n++; }
        if(n<1 || cap<0) { guest_local.last_error=87; RET(0); return; }
        int count=utf_convert(PTR(A2),n,PTR(dst),cap,wide,!!(A1&(wide?128:8)));
        if(count<0) { guest_local.last_error=count==-1?122:1113; count=0; }
        RET(count);
        return;
    }
#endif
    if(A0 && A0!=1252) boot_stop(BAD_STATE,"codepage",c->fn,A0);
    int n=(int)A3,cap=(int)AN(5);
    uint64_t dst=AN(4);
    if(n==-1) { n=1; while(wide?rd16(A2+2ull*(n-1)):rd8(A2+n-1)) n++; }
    if(n<1 || cap<0 || (cap && cap<n)) { guest_local.last_error=122; RET(0); return; }
    int replaced=0;
    if(cap) for(int i=0;i<n;i++) {
        if(wide) {
            int b=to_byte(rd16(A2+2*i));
            if(b<0) { b='?'; replaced=1; }
            wr8(dst+i,b);
        } else wr16(dst+2*i,western[rd8(A2+i)].ch);
    }
    if(wide && AN(7)) wr32(AN(7),replaced);
    RET(n);
}
K(MultiByteToWideChar) { convert(c,0); }
K(WideCharToMultiByte) { convert(c,1); }
K(GetStringTypeW) {
    if(A0!=1 || (int)A2<0) boot_stop(BAD_STATE,"chartype",A0,A2);
    for(int i=0;i<(int)A2;i++) {
        int b=to_byte(rd16(A1+2*i));
        wr16(A3+2*i,b<0?0:western[b].attr);
    }
    RET(1);
}
K(LCMapStringW) {
    int n=(int)A3,cap=(int)AN(5);
    if(!(A1&0x300) || n<0) boot_stop(BAD_STATE,"LCMap",A1,A3);
    if(cap && cap<n) { guest_local.last_error=122; RET(0); return; }
    if(cap) for(int i=0;i<n;i++) {
        uint16_t w=rd16(A2+2*i);
        int b=to_byte(w);
        wr16(AN(4)+2*i,b<0?w:(A1&0x100)?western[b].lower:western[b].upper);
    }
    RET(n);
}
K(GetModuleFileNameW) {
    const uint16_t *path=NULL;
    if(!A0 || A0==gimage_base) path=u"C:\\Games\\oriwotw.exe";
#ifdef LOAD_UNITY
    else if(module && A0==module->base) path=u"C:\\Games\\UnityPlayer.dll";
    else if(assembly_entered && A0==gmod_gameassembly.base) path=u"C:\\Games\\GameAssembly.dll";
#endif
    if(!path || !(uint32_t)A2 || !A1) { guest_local.last_error=path?87:126; RET(0); return; }
    unsigned len=0, capacity=A2;
    while(path[len]) len++;
    unsigned n=len<capacity?len:capacity-1;
    memcpy(PTR(A1),path,n*2); wr16(A1+2*n,0);
    if(len>=capacity) { guest_local.last_error=122; RET(capacity); }
    else RET(len);
}
#ifdef LOAD_UNITY
#include "settings.h"
#include "locale_win.h"
static unsigned profile_dirty;
static int profile_commit(void);
#include "files.h"
// COM apartment state per guest thread. The context identity is
// opaque. No COM server, interface marshaling or host credentials are exposed.
unsigned current_guest_worker(void){return active_worker;}
static struct { unsigned refs,model; uint64_t token; } apartments[MAX_WORKERS+1];
#define apartment apartments[active_worker]
void I_ole32_dll_CoCreateGuid(CPU *c) {
    if(!A0){RET(0x80004003u);return;}
    host_random(PTR(A0),16);
    wr8(A0+7,(rd8(A0+7)&15)|0x40);
    wr8(A0+8,(rd8(A0+8)&63)|0x80);
    RET(0);
}
void I_ole32_dll_StringFromGUID2(CPU *c) {
    // The first three fields of GUID are little-endian integers, Data4 is a byte array.
    static const unsigned char order[16]={3,2,1,0,5,4,7,6,8,9,10,11,12,13,14,15};
    static const char hex[]="0123456789ABCDEF";
    if(!A0 || !A1 || (int32_t)A2<39){RET(0);return;}
    unsigned char raw[16];
    for(unsigned i=0;i<16;i++)raw[i]=rd8(A0+order[i]);
    unsigned n=0;
    wr16(A1+2*n++,'{');
    for(unsigned i=0;i<16;i++){
        if(i==4 || i==6 || i==8 || i==10)wr16(A1+2*n++,'-');
        wr16(A1+2*n++,hex[raw[i]>>4]);
        wr16(A1+2*n++,hex[raw[i]&15]);
    }
    wr16(A1+2*n++,'}');
    wr16(A1+2*n,0);
    RET(n+1);
}
void I_ole32_dll_CoGetContextToken(CPU *c) {
    if(!A0) { RET(0x80004003u); return; }
    if(!apartment.refs) { RET(0x800401f0u); return; }
    wr64(A0,G(&apartment.token)); RET(0);
}
void I_ole32_dll_CoInitializeEx(CPU *c) {
    unsigned model=(unsigned)A1&2u;
    if(A0 || ((uint32_t)A1&~14u)) { RET(0x80070057u); return; }
    if(apartment.refs && apartment.model!=model) { RET(0x80010106u); return; }
    apartment.model=model;
    apartment.refs++;
    RET(apartment.refs>1?1:0);
}
void I_ole32_dll_CoInitialize(CPU *c) {
    uint64_t old=A1;
    c->rdx=2; I_ole32_dll_CoInitializeEx(c); c->rdx=old;
}
// No Windows COM class servers are installed on the guest desktop.
void I_ole32_dll_CoCreateInstance(CPU *c) {
    if(!AN(4) || !A0 || !A3) {RET(0x80004003u);return;}
    wr64(AN(4),0);
    RET(apartment.refs?0x80040154u:0x800401f0u);
}
void I_ole32_dll_CoUninitialize(CPU *c) {
    if(apartment.refs) apartment.refs--;
}
// One isolated Win32 guest session. This only registers names. It does not
// create a window or post any messages to the Android UI thread.
static uint8_t message_names[64][256];
unsigned message_count;
void I_user32_dll_RegisterWindowMessageA(CPU *c) {
    unsigned len=0;
    if(A0) while(len<256 && rd8(A0+len)) len++;
    if(!len || len==256) { guest_local.last_error=87; RET(0); return; }
    for(unsigned i=0;i<message_count;i++) {
        unsigned j=0;
        while(j<len && message_names[i][j]==rd8(A0+j)) j++;
        if(j==len && !message_names[i][j]) { RET(0xc000+i); return; }
    }
    if(message_count==64) { guest_local.last_error=8; RET(0); return; }
    memcpy(message_names[message_count],PTR(A0),len+1);
    RET(0xc000+message_count++);
}
// Stop on unsupported SRW contention. State is per lock, 0 is unlocked.
K(InitializeSRWLock) { wr64(A0,0); }
K(AcquireSRWLockExclusive) {
    if(rd64(A0)) boot_stop(BAD_STATE,"exclusive lock contention",c->fn,0);
    wr64(A0,UINT64_MAX);
}
K(ReleaseSRWLockExclusive) {
    if(rd64(A0)!=UINT64_MAX) boot_stop(BAD_STATE,"unowned exclusive lock",c->fn,0);
    wr64(A0,0);
}
K(AcquireSRWLockShared) {
    uint64_t n=rd64(A0);
    if(n>=UINT64_MAX-1) boot_stop(BAD_STATE,"shared lock contention",c->fn,0);
    wr64(A0,n+1);
}
K(ReleaseSRWLockShared) {
    uint64_t n=rd64(A0);
    if(!n || n==UINT64_MAX) boot_stop(BAD_STATE,"unowned shared lock",c->fn,0);
    wr64(A0,n-1);
}
K(InitializeConditionVariable) { wr64(A0,0); }
K(InitializeCriticalSectionEx) { I_kernel32_dll_InitializeCriticalSectionAndSpinCount(c); }
K(DeleteCriticalSection) {
    if(rd32(A0+12)) boot_stop(BAD_STATE,"critical section in use",c->fn,A0);
    memset(PTR(A0),0,40);
}
typedef struct { unsigned live, manual, signaled, limit; uint16_t name[260]; unsigned mutex,depth,owner; } BootEvent;
enum {EVENT_LIMIT=4096};
static BootEvent events[EVENT_LIMIT];
static BootEvent *event_slot(CPU *c) {
    if(A0<1 || A0>EVENT_LIMIT || !events[A0-1].live)
        boot_stop(BAD_STATE,"unknown handle",c->fn,A0);
    return &events[A0-1];
}
K(CreateEventW) {
    unsigned n=0;
    if(A3) {
        while(n<260 && rd16(A3+2*n)) n++;
        if(n>=260) { guest_local.last_error=123; RET(0); return; }
        if(n) for(unsigned i=0;i<EVENT_LIMIT;i++) if(events[i].live) {
            unsigned k=0;
            while(k<n && events[i].name[k]==rd16(A3+2*k)) k++;
            if(k==n && !events[i].name[k]) {
                if(events[i].mutex) { guest_local.last_error=6; RET(0); return; }
                events[i].live++; guest_local.last_error=183; RET(i+1); return;
            }
        }
    }
    for(unsigned i=0;i<EVENT_LIMIT;i++) if(!events[i].live) {
        events[i]=(BootEvent){1,!!A1,!!A2};
        if(n) memcpy(events[i].name,PTR(A3),2*n);
        guest_local.last_error=0;
        RET(i+1); return;
    }
    guest_local.last_error=8; RET(0);
}
K(CreateEventA) {
    uint16_t name[260];
    CPU args=*c;
    if(A3) {
        unsigned i;
        for(i=0;i<260;i++) {
            unsigned ch=rd8(A3+i);
            name[i]=western[ch].ch;
            if(!ch) break;
        }
        if(i==260) { guest_local.last_error=123; RET(0); return; }
        args.r9=G(name);
    }
    I_kernel32_dll_CreateEventW(&args);
    RET(args.rax);
}
// The name table is
// shared with events and is private to this single-use session.
static void create_mutex(CPU *c,int wide) {
    uint16_t name[260];
    unsigned n=0;
    if(A2) {
        while(n<260) {
            uint16_t ch=wide?rd16(A2+n*2):western[rd8(A2+n)].ch;
            if(!ch) break;
            name[n++]=ch;
        }
        if(n==260) { guest_local.last_error=123; RET(0); return; }
    }
    if(n) for(unsigned i=0;i<EVENT_LIMIT;i++) if(events[i].live) {
        unsigned j=0;
        while(j<n && events[i].name[j]==name[j]) j++;
        if(j==n && !events[i].name[n]) {
            if(!events[i].mutex) { guest_local.last_error=6; RET(0); return; }
            events[i].live++; guest_local.last_error=183; RET(i+1); return;
        }
    }
    for(unsigned i=0;i<EVENT_LIMIT;i++) if(!events[i].live) {
        events[i]=(BootEvent){.live=1,.mutex=1,.depth=!!A1,.owner=active_worker};
        if(n) memcpy(events[i].name,name,2*n);
        guest_local.last_error=0; RET(i+1); return;
    }
    guest_local.last_error=8; RET(0);
}
K(CreateMutexA) { create_mutex(c,0); }
K(CreateMutexW) { create_mutex(c,1); }
K(ReleaseMutex) {
    BootEvent *e=event_slot(c);
    if(!e->mutex || !e->depth || e->owner!=active_worker) { guest_local.last_error=e->mutex?288:6; RET(0); return; }
    e->depth--; RET(1);
}
#include "workers.h"
// A bounded snapshot of the current translated function, no guest heap access.
uint64_t guest_progress_fn(unsigned *counters){
    unsigned id=__atomic_load_n(&observed_worker,__ATOMIC_RELAXED);
    counters[0]=id;
    counters[1]=__atomic_load_n(&worker_count,__ATOMIC_RELAXED);
    counters[2]=__atomic_load_n(&worker_switches,__ATOMIC_RELAXED);
    if(id>MAX_WORKERS)return 0;
    CPU *cpu=id?&workers[id].cpu:&state.cpu;
    uint64_t fn=__atomic_load_n(&cpu->fn,__ATOMIC_RELAXED);
    return fn>=0x140000000ull && fn<0x170000000ull?fn:0;
}

#include "desktop.h"
#include "registry.h"
#include "profile.h"
K(DuplicateHandle) {
    if(A0==UINT64_MAX && A2==UINT64_MAX && A3 && pipe_type(A1) && (unsigned)AN(6)==2) {
        for(unsigned i=0;i<32;i++) if(!pipe_table[i]) {
            pipe_table[i]=pipe_type(A1);
            wr64(A3,PIPE_INPUT+i);RET(1);return;
        }
        guest_local.last_error=4;RET(0);return;
    }
    if(A0==UINT64_MAX && A2==UINT64_MAX && A3 && opened(A1) && (unsigned)AN(6)==2) {
        ConfigFile *src=opened(A1);
        unsigned alias=bind_file(src);
        if(alias) {
            if(src->data==engine_log) log_handles++;
            wr64(A3,alias); RET(1); return;
        }
        guest_local.last_error=4;RET(0);return;
    }
    if(A0!=UINT64_MAX || A2!=UINT64_MAX || thread_index(A1)<0) {
        guest_local.last_error=6; RET(0); return;
    }
    unsigned options=AN(6);
    if(!A3 || (options&~3u) || !(options&2u)) { guest_local.last_error=87; RET(0); return; }
    for(unsigned i=0;i<THREAD_LIMIT;i++) if(!thread_handles[i]) {
        thread_handles[i]=thread_index(A1)+1;
        if((options&1) && A1-THREAD_BASE<THREAD_LIMIT) thread_handles[A1-THREAD_BASE]=0;
        wr64(A3,THREAD_BASE+i);
        RET(1); return;
    }
    guest_local.last_error=4; RET(0);
}
K(GetThreadPriority) {
    int id=thread_index(A0);
    if(id<0) { guest_local.last_error=6; RET(0x7fffffffu); return; }
    RET((uint32_t)workers[id].priority);
}
K(GetExitCodeThread) {
    int id=thread_index(A0);
    if(id<0 || !A1) { guest_local.last_error=A1?6:87; RET(0); return; }
    wr32(A1,workers[id].finished?workers[id].code:259); RET(1);
}
K(CloseHandle) {
    if(pipe_type(A0)) {
        pipe_table[A0-PIPE_INPUT]=0;
        for(unsigned i=0;i<3;i++) if(stdio_handles[i]==A0) stdio_handles[i]=0;
        RET(1);return;
    }
    if(A0==MAPPING_HANDLE) {
        if(!mapping_size) { guest_local.last_error=6; RET(0); return; }
        mapping_size=0; RET(1); return;
    }
    if(A0-THREAD_BASE<THREAD_LIMIT) {
        if(thread_index(A0)<0) { guest_local.last_error=6; RET(0); return; }
        thread_handles[A0-THREAD_BASE]=0;
        RET(1); return;
    }
    ConfigFile *file=opened(A0);
    if(file) {
        if(file->data==engine_log) log_handles--;
        file_index[A0-CONFIG_BASE]=NULL;
        file->live--;
        if(!file->live && file->session && file->writable && !session_flush(file->session,1)){
            guest_local.last_error=112;RET(0);return;
        }
    }
    else if(A0-CONFIG_BASE<FILE_LIMIT) { guest_local.last_error=6; RET(0); return; }
    else if(A0-1>=EVENT_LIMIT || !events[A0-1].live) {guest_local.last_error=6;RET(0);return;}
    else event_slot(c)->live--;
    RET(1);
}
K(CreateSemaphoreW) {
    if(A3) boot_stop(BAD_STATE,"named semaphore",c->fn,A3);
    if((int)A2<=0 || (unsigned)A1>(unsigned)A2) {guest_local.last_error=87; RET(0); return;}
    for(unsigned i=0;i<EVENT_LIMIT;i++) if(!events[i].live) {
        events[i]=(BootEvent){1,0,(unsigned)A1,(unsigned)A2};
        RET(i+1); return;
    }
    guest_local.last_error=8; RET(0);
}
K(ReleaseSemaphore) {
    BootEvent *e=event_slot(c);
    if(!e->limit || (int)A1<=0 || A1>e->limit-e->signaled) {guest_local.last_error=298; RET(0); return;}
    if(A2) wr32(A2,e->signaled);
    e->signaled+=A1;
#ifdef ORI_DUAL_TRIAL
    if(__builtin_expect(dual_mode!=0,0))dual_signal(A0);
#endif
    RET(1);
#ifdef ORI_SPLIT_TRIAL
    if(__builtin_expect(split_mode==2,0))split_signal(c,A0);
#endif
}
K(SetEvent) {
    BootEvent *e=event_slot(c);
#if defined(ORI_DUAL_TRIAL) || defined(ORI_SPLIT_TRIAL)
    unsigned changed=!e->signaled;
#endif
    e->signaled=1;
#ifdef ORI_DUAL_TRIAL
    if(__builtin_expect(dual_mode!=0,0) && changed)dual_signal(A0);
#endif
    RET(1);
#ifdef ORI_SPLIT_TRIAL
    if(__builtin_expect(split_mode==2,0) && changed)split_signal(c,A0);
#endif
}
K(ResetEvent) { event_slot(c)->signaled=0; RET(1); }
K(WaitForSingleObject) { wait_one(c); }
K(WaitForSingleObjectEx) { wait_one(c); }
// Opaque IDs for the guest thread's desktop and its window station. No host
// desktop or Android windows are enumerated.
enum { GUEST_DESKTOP=0x4001, GUEST_STATION=0x4002 };
void I_user32_dll_GetThreadDesktop(CPU *c) {
    if((uint32_t)A0!=guest_local.tid) { guest_local.last_error=1444; RET(0); return; }
    RET(GUEST_DESKTOP);
}
void I_user32_dll_GetProcessWindowStation(CPU *c) { RET(GUEST_STATION); }
static void object_info(CPU *c,int wide) {
    if(A0!=GUEST_DESKTOP && A0!=GUEST_STATION) { guest_local.last_error=6; RET(0); return; }
    int station=A0==GUEST_STATION;
    uint64_t required=AN(4);
    const char *name=NULL;
    if(A1==2) name=station?"WinSta0":"Default";
    else if(A1==3) name=station?"WindowStation":"Desktop";
    else if(A1!=1) boot_stop(BAD_STATE,"desktop info class",c->fn,A1);
    unsigned len=0;
    if(name) while(name[len]) len++;
    unsigned size=name?(len+1)*(wide?2:1):12;
    if(required) wr32(required,size);
    if(!A2 || (uint32_t)A3<size) { guest_local.last_error=122; RET(0); return; }
    if(!name) {
        memset(PTR(A2),0,size);
        if(station) wr32(A2+8,1);
    } else if(wide) {
        for(unsigned i=0;i<=len;i++) wr16(A2+2*i,name[i]);
    } else memcpy(PTR(A2),name,size);
    RET(1);
}
void I_user32_dll_GetUserObjectInformationA(CPU *c) { object_info(c,0); }
void I_user32_dll_GetUserObjectInformationW(CPU *c) { object_info(c,1); }
#endif
#ifdef LOAD_UNITY
// Paired process-local transformations for the Windows CRT registration lists.
static uint64_t pointer_key(void) { return state.host.filetime ^ state.host.ticks ^ G(&state); }
K(EncodePointer) { RET(A0 ^ pointer_key()); }
K(DecodePointer) { RET(A0 ^ pointer_key()); }
#endif
#ifdef LOAD_UNITY
K(GetCurrentThread) { RET((uint64_t)-2); }
K(GetCurrentProcess) { RET((uint64_t)-1); }
#endif
#ifdef LOAD_UNITY
K(GetSystemTimes) {
    // One host thread runs all four virtual processors cooperatively.
    // Kernel time in the Win32 API includes idle ticks.
    uint64_t user=0,system=0;
    if(!host_usage_100ns(&user,&system)){guest_local.last_error=31;RET(0);return;}
    const uint64_t now=(host_ticks()/100)*GUEST_CPUS;
    static uint64_t last_idle;
    uint64_t idle=now>user+system?now-user-system:0;
    if(idle<last_idle) idle=last_idle;
    else last_idle=idle;
    if(A0) wr64(A0,idle);
    if(A1) wr64(A1,system+idle);
    if(A2) wr64(A2,user);
    RET(1);
}
K(GetThreadTimes) {
    if(!current_thread(A0)) {guest_local.last_error=6; RET(0); return;}
    // The guest thread starts at our loader epoch. The freestanding test has no clock.
    uint64_t ticks=thread_clock_100ns();
    wr64(A1,state.host.filetime); wr64(A2,0); wr64(A3,0); wr64(AN(4),ticks);
    RET(1);
}
K(TlsFree) {
    if(A0>=state.next_tls) {guest_local.last_error=87; RET(0); return;}
    guest_local.tls[A0]=0; RET(1);
}
// Only data pages owned by this loader. There is no executable memory or JIT.
#define PAGE_POOL_LIMIT (2048ull*1024*1024)
extern uintptr_t host_reservation(size_t) __attribute__((weak));
static _Alignas(65536) uint8_t offline_pages[64*1024*1024];
static uint8_t *pages=offline_pages;
static size_t page_limit=sizeof offline_pages;
typedef struct { size_t first,end; unsigned initial; } Allocation;
static Allocation allocations[PAGE_POOL_LIMIT/65536];
static unsigned allocation_count;
static Allocation *allocation_at(size_t offset) {
    for(unsigned i=0;i<allocation_count;i++)
        if(offset>=allocations[i].first && offset<allocations[i].end) return &allocations[i];
    return NULL;
}
static uint8_t modes[PAGE_POOL_LIMIT/4096];
static size_t next_page;
#if defined(POCO_SCENE) && defined(AK_OFFLINE)
// Valid only while the translated scheduler holds the guest. No mapped
// graphics pointers, image data, address wrap, guard pages or guest stacks.
int ori_guest_range(uintptr_t address,size_t length,int write){
    if(!length || address>UINTPTR_MAX-length)return 0;
    if(host_arena && length<=state.used && address-G(host_arena)<=state.used-length)return 1;
    if(pages==offline_pages || length>next_page || address-G(pages)>next_page-length)return 0;
    size_t off=address-G(pages);
    for(size_t i=off>>12;i<=((off+length-1)>>12);i++)
        if(modes[i]!=4 && (write || modes[i]!=2))return 0;
    return 1;
}
#endif
static int set_pages(size_t off,size_t n,unsigned mode) {
    if(mode!=1 && mode!=2 && mode!=4) return -1;
    if(off>=page_limit || n>page_limit-off || (off&4095) || !n) return -1;
    n=(n+4095)&~4095ull;
    if(host_pages(G(pages)+off,n,mode)) return -1;
    memset(modes+off/4096,mode,n/4096);
    return 0;
}
K(VirtualAlloc) {
    if(!allocation_count && host_reservation && pages==offline_pages){
        uintptr_t p=host_reservation(PAGE_POOL_LIMIT);
        if(p){ pages=PTR(p);page_limit=PAGE_POOL_LIMIT; }
    }
    if(A0 || (A2!=0x1000 && A2!=0x3000) || (A3!=1 && A3!=2 && A3!=4))
        boot_stop(BAD_STATE,"page attributes",A2,A3);
    if(set_pages(next_page,A1,A3))
        boot_stop(BAD_STATE,"unsupported page allocation",c->fn,A1);
    allocations[allocation_count++]=(Allocation){next_page,next_page+((A1+4095)&~4095ull),(unsigned)A3};
    RET(G(pages)+next_page);
    next_page+=(A1+65535)&~65535ull;
}
K(VirtualProtect) {
    size_t off=A0-G(pages);
    Allocation *a=allocation_at(off);
    if(!a || !A1 || A1>a->end-off || !A3) { guest_local.last_error=487; RET(0); return; }
    unsigned old=modes[off/4096];
    if(!old || set_pages(off&~4095ull,A1+(off&4095),A2)) boot_stop(BAD_STATE,"page mode",c->fn,A2);
    wr32(A3,old);
    RET(1);
}
K(VirtualQuery) {
    if(A2<48 || !A1) { guest_local.last_error=87; RET(0); return; }
    uint64_t page=A0&~4095ull;
    uint64_t base=0, size=0;
    unsigned protection=4, type=0x20000;
    for(unsigned i=1;i<=worker_count;i++) {
        CPU *t=&workers[i].cpu;
        if(page>=t->stack_lo && page<t->stack_hi) {
            base=t->stack_lo; size=t->stack_hi-base;
        }
    }
    if(page-G(state.stack)<sizeof state.stack) {
        base=G(state.stack); size=sizeof state.stack;
    } else if(page-G(heap_base)<heap_limit) {
        base=G(heap_base); size=heap_limit;
    } else if(page-METADATA_BASE<live_view) {
        base=METADATA_BASE; size=(live_view+4095ull)&~4095ull;
        protection=2; type=0x40000;
    }
    if(size) {
        memset(PTR(A1),0,48);
        wr64(A1,page); wr64(A1+8,base); wr32(A1+16,protection);
        wr64(A1+24,base+size-page); wr32(A1+32,0x1000);
        wr32(A1+36,protection); wr32(A1+40,type);
        RET(48); return;
    }
    size_t off=page-G(pages);
    Allocation *a=allocation_at(off);
    if(!a) {
        // The GC walks backward one page at a time until it reaches a gap.
        // Describe only the guest address space, never the host process.
        uint64_t end=0x7fffffff0000ull;
        if(page>=end) { guest_local.last_error=87; RET(0); return; }
        const struct { uint64_t start,length; } areas[]={
            {gimage_base,gimage_size},
            {gmod_unityplayer.base,gmod_unityplayer.size},
            {gmod_gameassembly.base,gmod_gameassembly.size},
            {METADATA_BASE,live_view},
            {G(state.stack),sizeof state.stack},
            {G(heap_base),heap_limit}
        };
        for(unsigned i=0;i<sizeof areas/sizeof areas[0];i++) {
            uint64_t start=areas[i].start,len=areas[i].length;
            if(!len) continue;
            if(page-start<len) {
                // PE section protections are not modeled yet.
                boot_stop(BAD_STATE,"image page query",c->fn,page);
            }
            if(start>page && start<end) end=start;
        }
        for(unsigned i=1;i<=worker_count;i++) {
            uint64_t start=workers[i].cpu.stack_lo;
            if(start>page && start<end) end=start;
        }
        for(unsigned i=0;i<allocation_count;i++) {
            uint64_t start=G(pages)+allocations[i].first;
            if(start>page && start<end) end=start;
        }
        memset(PTR(A1),0,48);
        wr64(A1,page); wr64(A1+24,end-page);
        wr32(A1+32,0x10000); // MEM_FREE
        RET(48); return;
    }
    unsigned mode=modes[off/4096];
    size_t end=off+4096;
    while(end<a->end && modes[end/4096]==mode) end+=4096;
    memset(PTR(A1),0,48);
    wr64(A1,G(pages)+off);
    wr64(A1+8,G(pages)+a->first);
    wr32(A1+16,a->initial);
    wr64(A1+24,end-off);
    wr32(A1+32,0x1000); // MEM_COMMIT
    wr32(A1+36,mode);
    wr32(A1+40,0x20000); // MEM_PRIVATE
    RET(48);
}
#endif
#ifdef LOAD_UNITY
// This host has no Windows child process environment. Let the caller handle
// ERROR_NOT_SUPPORTED rather than inventing a functioning pipe or child.
K(CreatePipe) { guest_local.last_error=50; RET(0); }
// The guest profile is C:\Users\Player. Never query the Android or host account.
static void profile_identity(CPU *c,const char *value,int wide,int computer){
    if(!A1){guest_local.last_error=87;RET(0);return;}
    unsigned needed=(unsigned)strlen(value)+1;
    if(rd32(A1)<needed){
        wr32(A1,needed);
        guest_local.last_error=computer?111:122;
        RET(0);return;
    }
    if(!A0){guest_local.last_error=87;RET(0);return;}
    if(wide){
        for(unsigned i=0;i<needed;i++)wr16(A0+2*i,(unsigned char)value[i]);
    }else memcpy(PTR(A0),value,needed);
    // GetComputerName omits the terminator only on success.
    wr32(A1,needed-computer);
    RET(1);
}
void I_advapi32_dll_GetUserNameW(CPU *c){profile_identity(c,"Player",1,0);}
void I_advapi32_dll_GetUserNameA(CPU *c){profile_identity(c,"Player",0,0);}
K(GetComputerNameW){profile_identity(c,"ANDROID",1,1);}
// No Windows security provider exists in this Android process. Do not
// manufacture a token, an integrity level or any host permissions.
void I_advapi32_dll_OpenProcessToken(CPU *c) {
    guest_local.last_error=50;
    RET(0);
}
K(CreateProcessW) { guest_local.last_error=50; RET(0); }
// There is no Internet Explorer profile on this offline device.
// No proxy discovery, host settings or Android networking are used.
void I_winhttp_dll_WinHttpGetIEProxyConfigForCurrentUser(CPU *c){
    if(!A0){guest_local.last_error=87;RET(0);return;}
    memset(PTR(A0),0,32);
    guest_local.last_error=2; // ERROR_FILE_NOT_FOUND
    RET(0);
}
// Win64 WSADATA. Track startup references only. No sockets or network access.
static unsigned winsock_refs;
void I_ws2_32_dll__115(CPU *c) {
    unsigned major=A0&255, minor=(A0>>8)&255;
    if(!A1) { RET(10014); return; }
    unsigned chosen=0x202;
    if(major==1) chosen=minor?0x101:1;
    if(major==2 && minor<2) chosen=2+(minor<<8);
    wr16(A1,chosen); wr16(A1+2,0x202);
    wr16(A1+4,major==1?0x7fff:0);
    wr16(A1+6,major==1?0xffbb:0);
    memcpy(PTR(A1+16),"WinSock 2.0",12);
    memcpy(PTR(A1+273),"Running",8);
    if(!major) { RET(10092); return; }
    winsock_refs++;
    RET(0);
}
void I_ws2_32_dll__116(CPU *c) {
    if(!winsock_refs) { guest_local.last_error=10093; RET(0xffffffffu); return; }
    winsock_refs--;
    RET(0);
}
// The app requests no network access. Return INVALID_SOCKET and the
// corresponding Winsock status rather than handing out a fictitious socket.
void I_ws2_32_dll__23(CPU *c) {
    guest_local.last_error=winsock_refs?10050:10093;
    RET(UINT64_MAX);
}
void I_ws2_32_dll_WSASocketA(CPU *c){I_ws2_32_dll__23(c);}
void I_ws2_32_dll_getaddrinfo(CPU *c){
    if(A3)wr64(A3,0);
    guest_local.last_error=!winsock_refs?10093:!A3?10014:(!A0 && !A1)?11001:11002;
    RET(guest_local.last_error);
}
void I_ws2_32_dll__111(CPU *c) { RET(guest_local.last_error); }
K(SetErrorMode) { static uint32_t mode; uint32_t prev=mode; mode=A0; RET(prev); }
#endif
#ifdef LOAD_UNITY
static unsigned leap_count(unsigned year) { return year/4-year/100+year/400; }
K(SystemTimeToFileTime) {
    static const unsigned month_days[12]={31,28,31,30,31,30,31,31,30,31,30,31};
    unsigned y=rd16(A0),m=rd16(A0+2),d=rd16(A0+6);
    unsigned h=rd16(A0+8),min=rd16(A0+10),s=rd16(A0+12),ms=rd16(A0+14);
    unsigned leap=leap_count(y)-leap_count(y-1);
    if(y<1601 || y>30827 || !m || m>12 || !d || d>month_days[m-1]+(m==2?leap:0)
       || h>=24 || min>=60 || s>=60 || ms>=1000) { guest_local.last_error=87; RET(0); return; }
    uint64_t days=(y-1601)*365ull+leap_count(y-1)-leap_count(1600)+d-1;
    for(unsigned i=1;i<m;i++) days+=month_days[i-1]+(i==2?leap:0);
    wr64(A1,((((days*24+h)*60+min)*60+s)*1000+ms)*10000);
    RET(1);
}
#endif
#ifdef LOAD_UNITY
// Track guest frames on the normal path. A throw requires an unwinder and must
// stop the test rather than returning from a failed call.

void rt_eh_site(CPU *c) {
    Worker *w=workers+active_worker;
    uint64_t *frames=w->frames;
    unsigned nframes=w->frame_count;
    while(nframes && frames[nframes-1]<=c->rsp) nframes--;
    if(nframes==64) boot_stop(BAD_STATE,"EH frame capacity",c->fn,nframes);
    frames[nframes++]=c->rsp;
    w->frame_count=nframes;
}
static int managed_address(uint64_t addr,unsigned bytes) {
    if(!bytes || bytes>1048576 || addr+bytes<addr) return 0;
    if(bytes<=heap_limit && addr-G(heap_base)<=heap_limit-bytes) return 1;
    if(addr-METADATA_BASE<=METADATA_SIZE-bytes) return 1;
    if(addr-gmod_gameassembly.base<=gmod_gameassembly.size-bytes) return 1;
    if(addr-G(pages)>page_limit-bytes) return 0;
    for(size_t k=(addr-G(pages))/4096;k<=(addr+bytes-1-G(pages))/4096;k++)
        if(modes[k]<2) return 0;
    return 1;
}
// Only identifiers from the registered managed metadata may reach this trace.
static int metadata_identifier(uint64_t address,char *dest){
    if(address-METADATA_BASE>METADATA_SIZE-64)return 0;
    for(unsigned i=0;i<63;i++){
        unsigned ch=rd8(address+i);
        dest[i]=ch;
        if(!ch)return i>0;
        if(!(ch>='A' && ch<='Z') && !(ch>='a' && ch<='z') &&
           !(ch>='0' && ch<='9') && ch!='_' && ch!='.' && ch!='<' && ch!='>')return 0;
    }
    return 0;
}
int guest_method_label(uint64_t method,char *type,char *name){
    if(!managed_address(method,32))return 0;
    uint64_t klass=rd64(method+24);
    return managed_address(klass,24) && metadata_identifier(rd64(klass+16),type)
        && metadata_identifier(rd64(method+16),name);
}
static void managed_error(CPU *c,uint64_t wrapper){
    if((wrapper<c->stack_lo || wrapper>c->stack_hi-8) && !managed_address(wrapper,8))return;
    uint64_t ex=rd64(wrapper);
    if(!managed_address(ex,64)) return;
    uint64_t klass=rd64(ex);
    if(!managed_address(klass,32)) return;
    uint64_t name=rd64(klass+16);
    if(!managed_address(name,96)) return;
    unsigned n=0;
    while(n<95 && rd8(name+n)>=32 && rd8(name+n)<127){guest_debug[n]=rd8(name+n);n++;}
    if(n<2)return;
    guest_debug[n++]=32;
    uint64_t msg=rd64(ex+24);
    if(managed_address(msg,20)){
        unsigned size=rd32(msg+16);
        if(size>300)size=300;
        if(managed_address(msg,20+2*size))
            for(unsigned i=0;i<size;i++) {
                unsigned ch=rd16(msg+20+2*i);
                guest_debug[n++]=ch>=32 && ch<127?ch:63;
            }
    }
    guest_debug[n]=0;
}
K(RaiseException) {
    // Legacy Win64 thread-name notification. Never swallow other exceptions.
    if((uint32_t)A0==0x406d1388 && !(uint32_t)A1 && ((uint32_t)A2==3 || (uint32_t)A2==4) &&
       A3 && rd32(A3)==0x1000 && !rd32(A3+20) && rd64(A3+8)) {
        unsigned tid=rd32(A3+16);
        // A notification with no assigned ID cannot name a Win32 thread.
        if(!tid)return;
        if(tid==0xffffffffu) tid=guest_local.tid;
        for(unsigned i=0;i<=worker_count;i++) if(tid==workers[i].tid ||
                                               (i==active_worker && tid==guest_local.tid)) {
            char *dst=workers[i].name;
            unsigned j=0;
            while(j+1<sizeof workers[i].name && (dst[j]=rd8(rd64(A3+8)+j))) j++;
            dst[j]=0;
            return;
        }
    }
    if((uint32_t)A0==0x406d1388 && A3 && A2>=3)
        boot_stop(BAD_STATE,"thread name format",((uint64_t)(uint32_t)A2<<32)|rd32(A3),rd64(A3+16));
    if((uint32_t)A0==0xe06d7363 && A2==4 && A3>=c->stack_lo && A3<=c->stack_hi-32){
        unsigned n=0;
        for(uint64_t sp=c->rsp;sp>=c->stack_lo && sp<c->stack_hi-7 && sp-c->rsp<16384 && n<63;sp+=8){
            uint64_t pc=rd64(sp);
            if((pc-module->base>=0x1000 && pc-module->base<0x1212000) ||
               (pc-gmod_gameassembly.base>=0x1000 && pc-gmod_gameassembly.base<0x3258000))
                guest_callers[n++]=(uint32_t)(pc-module->base);
        }
        guest_callers[n]=0;
        uint64_t base=rd64(A3+24),th=rd64(A3+16);
        uint64_t len=base==module->base?module->size:base==gmod_gameassembly.base?gmod_gameassembly.size:0;
        if(len && th-base<len-16){
            uint64_t list=base+rd32(th+12);
            if(list-base<len-8 && rd32(list)){
                uint64_t type=base+rd32(list+4);
                if(type-base<len-8){
                    uint64_t name=base+rd32(type+4)+16;
                    if(name-base<len-256) {
                        unsigned i=0;
                        while(i<255 && rd8(name+i)){guest_debug[i]=rd8(name+i);i++;}
                        guest_debug[i]=0;
                        if(import_match("",".?AUIl2CppExceptionWrapper@@",guest_debug))
                            managed_error(c,rd64(A3+8));
                        extern void probe_exception(CPU *,uint64_t,uint64_t) __attribute__((weak));
                        if(probe_exception) probe_exception(c,rd64(A3+8),th);
                    }
                }
            }
        }
    }
    boot_stop(BAD_STATE,"exception requires unwind",c->fn,A0);
}
#include "unwind.h"
K(RtlCaptureContext) {
    uint64_t out=A0;
    if(!out) boot_stop(BAD_STATE,"CONTEXT address",c->fn,0);
    memset(PTR(out),0,1232);
    wr32(out+48,0x10000b); wr32(out+52,c->mxcsr);
    wr16(out+56,0x33);wr16(out+66,0x2b);wr32(out+68,0x202);
    memcpy(PTR(out+120),&c->rax,128);
    wr64(out+152,c->rsp+8);
    wr64(out+248,rd64(c->rsp));
    wr32(out+280,c->mxcsr);
    memcpy(PTR(out+416),c->xmm,256);
}
K(RtlLookupFunctionEntry) {
    uint64_t base=0,size=0,pc=A0;
    if(pc-gimage_base<gimage_size) {base=gimage_base;size=gimage_size;}
    if(module && pc-module->base<module->size) {base=module->base;size=module->size;}
    if(assembly_entered && pc-gmod_gameassembly.base<gmod_gameassembly.size) {
        base=gmod_gameassembly.base;size=gmod_gameassembly.size;
    }
    if(!base || !A1) {RET(0);return;}
    uint64_t nt=rd32(base+60);
    if(nt+168>size) {RET(0);return;}
    uint64_t start=rd32(base+nt+160),bytes=rd32(base+nt+164);
    if(start+bytes>size || bytes%12) {RET(0);return;}
    unsigned lo=0,hi=bytes/12;
    while(lo<hi) {
        unsigned mid=(lo+hi)/2;
        uint64_t info=base+start+mid*12;
        if(pc-base<rd32(info)) hi=mid;
        else if(pc-base>=rd32(info+4)) lo=mid+1;
        else {wr64(A1,base);RET(info);return;}
    }
    RET(0);
}
K(RtlCaptureStackBackTrace) {
    // Walk the Win64 guest stack, never addresses from the Android host.
    uint32_t skip=A0,want=A1,used=0,hash=0;
    if(!A2 || !want || skip>65535) {RET(0);return;}
    if(want>65535-skip) want=65535-skip;
    _Alignas(16) uint8_t context[1232]={0};
    uint64_t args[9]={0},anchor=0,image=0;
    CPU frame=*c;
    frame.rcx=G(context);
    I_kernel32_dll_RtlCaptureContext(&frame);
    args[5]=G(context);args[7]=G(&anchor);
    for(unsigned depth=0;depth<skip+want;depth++){
        uint64_t pc=rd64(G(context)+248),sp=rd64(G(context)+152);
        if(!pc || sp<c->stack_lo || sp>c->stack_hi-8) break;
        if(pc-gimage_base>=gimage_size && (!module || pc-module->base>=module->size) &&
           (!assembly_entered || pc-gmod_gameassembly.base>=gmod_gameassembly.size)) break;
        if(depth>=skip) {wr64(A2+8*used++,pc);hash+=(uint32_t)pc;}
        if(used==want) break;
        frame.rcx=pc-1;frame.rdx=G(&image);frame.r8=0;
        I_kernel32_dll_RtlLookupFunctionEntry(&frame);
        if(!frame.rax){
            wr64(G(context)+248,rd64(sp));wr64(G(context)+152,sp+8);
        } else {
            frame.rcx=0;frame.rdx=image;frame.r8=pc-1;frame.r9=frame.rax;
            frame.rsp=G(args);
            I_kernel32_dll_RtlVirtualUnwind(&frame);
        }
        if(rd64(G(context)+152)<=sp)break;
    }
    if(A3) wr32(A3,hash);
    RET(used);
}
K(RtlPcToFileHeader) {
    uint64_t b=loaded_image(A0);
    if(A1) wr64(A1,b);
    RET(b);
}
#endif

