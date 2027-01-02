#ifndef _GNU_SOURCE
#define _GNU_SOURCE 1
#endif
#include <jni.h>
#include <android/native_window_jni.h>
#include <stdint.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <stdio.h>
#include <string.h>
#include <android/log.h>
#include "engine_files.h"
#include "scene_sizes.h"
#if defined(MANAGED_EH) && defined(ORI_RCPC_TRIAL)
#include <inttypes.h>
#include <stdlib.h>
#include "worker_cost.h"
#include <time.h>
#include <sched.h>
#include <sys/resource.h>
#ifdef ORI_LOGIC_TRIAL
#include "logic_trial.h"
#include "cpu_owner.h"
#endif
#ifdef ORI_NATIVE_JOBS
#include "scheduler.h"
extern unsigned ori_rcpc_enabled(void);
#endif
#endif

#include <unistd.h>
#include <stdatomic.h>
extern unsigned keys_consumed;
extern _Atomic uint64_t ori_bc7_blocks __attribute__((weak));
extern void push_key(unsigned,unsigned,unsigned);
JNIEXPORT void JNICALL Java_com_poiopro_orinative_MainActivity_key(JNIEnv *env,jclass cls,
    jint vk,jboolean down,jint ms){
    push_key(vk,down,ms);
}
extern void push_pointer(unsigned,unsigned,unsigned,unsigned);
JNIEXPORT void JNICALL Java_com_poiopro_orinative_MainActivity_pointer(JNIEnv *env,jclass cls,
    jint x,jint y,jint action,jint ms){
    push_pointer(x,y,action,ms);
}
static _Atomic int requested_level=-1;
static _Atomic uint64_t scene_bytes;
#include "../scene.h"
#include "scene_window.h"
#include "scene_mips.h"
// Trace only the virtual scene namespace, never Android documents or URIs.
void host_lookup(const char *op,uint64_t addr,int wide) {
    if(addr && !wide && (!strcmp(op,"ak-offline") || !strcmp(op,"ak-missing"))){
        static unsigned reports;
        const char *s=(const char *)addr;
        if(reports<80 && !strncmp(s,"CSharp_",7)){
            unsigned n=7;
            while(n<100 && ((s[n]>='a' && s[n]<='z') || (s[n]>='A' && s[n]<='Z') ||
                  (s[n]>='0' && s[n]<='9') || s[n]=='_'))n++;
            if(n<100 && !s[n]){
                reports++;
                __android_log_print(ANDROID_LOG_INFO,"OriAudio","%s %s",op,s);
            }
        }
        return;
    }
    int denied=!strcmp(op,"denied-dir") || !strcmp(op,"denied-file") || !strcmp(op,"readonly");
    if(!addr || (!denied && strcmp(op,"open") && strcmp(op,"stat") && strcmp(op,"library")))return;
    char path[140]={0};
    for(unsigned i=0;i<sizeof(path)-1;i++){
        unsigned ch=wide?((const uint16_t*)addr)[i]:((const unsigned char*)addr)[i];
        if(!ch)break;
        if(ch<32 || ch>126)return;
        path[i]=(char)(ch=='/'?'\\':ch);
    }
    char *file=strrchr(path,'\\');
    const char *base=file?file+1:path;
    if(denied){
        static unsigned reports;
        if(reports++>=16)return;
        const char *category="unrecognized";
        const char *relative="";
        if(!strncasecmp(path,"C:\\Games\\",9)){category="game";relative=path+9;}
        else if(!strncasecmp(path,"C:\\Users\\Player\\",16)){category="profile";relative=path+16;}
        size_t n=strspn(relative,"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ _.-\\");
        if(relative[n] || n>=100)relative="(redacted)";
        __android_log_print(ANDROID_LOG_INFO,"OriProfile","op=%s root=%s relative=%s",op,category,relative);
        return;
    }
    if(!strcmp(op,"library")){
        static unsigned noted;
        if(!noted && (!strncasecmp(base,"AkSoundEngine",13) ||
            !strncasecmp(base,"Wwise",5) || !strncasecmp(base,"AkUnity",7))){
            noted=1;
            __android_log_print(ANDROID_LOG_INFO,"OriAudio","Guest requested Wwise library");
        }
        return;
    }
    const char *suffix=strrchr(base,'.');
    if(suffix && (!strcasecmp(suffix,".bnk") || !strcasecmp(suffix,".wem") || !strcasecmp(suffix,".resource"))){
        static unsigned logged;
        if(logged<32){
            unsigned i=0;
            for(;i<90 && base[i];i++){
                char ch=base[i];
                if(!(ch>='0' && ch<='9') && !(ch>='A' && ch<='Z') && !(ch>='a' && ch<='z') &&
                   ch!='_' && ch!='-' && ch!='.' && ch!=' ')return;
            }
            if(i && i<90){
                __android_log_print(ANDROID_LOG_INFO,"OriAudio","Guest %s %s",op,base);
                logged++;
            }
        }
        return;
    }
    if(!file || (strncasecmp(path,"C:\\Games\\oriwotw_Data\\",22) && strncasecmp(path,"oriwotw_Data\\",13)))return;
    file++;
    if(strncasecmp(file,"level",5) && strncasecmp(file,"sharedassets",12) && strncasecmp(file,"resources.assets",16))return;
    static char last[140];
    static int opened;
    int open_now=!strcmp(op,"open");
    if(open_now && !strncasecmp(file,"level",5)){
        const char *p=file+5;
        int id=0;
        while(*p>='0' && *p<='9' && p-file<9)id=id*10+(*p++-'0');
        if(p>file+5 && !*p)atomic_store(&requested_level,id);
    }
    if(open_now==opened && !strcmp(file,last))return;
    strcpy(last,file);
    opened=open_now;
    __android_log_print(ANDROID_LOG_INFO,"OriAssets","%s %s",op,file);
}
// Report only fixed categories. Do not forward the actual Unity text, file
// names, local account details, URLs or other payloads to the Android log.
void engine_categories(const uint8_t *buf,unsigned size){
    const char *const keys[]={"Steam","Wwise","AkSoundEngine","FMOD","missing script",
        "could not load","not found","failed to load","not supported","unsupported shader",
        "Failed to initialize","D3D11","invalid texture","out of memory","shader error",
        "type initialization","XInput","GDK","no camera","is missing","NullReferenceException",
        "unavailable","Xbox","Failed to create","Rewired","No such file","InputManager"};
    static unsigned seen;
    for(unsigned i=0;i<sizeof keys/sizeof *keys;i++){
        if(seen&(1u<<i))continue;
        size_t n=strlen(keys[i]);
        for(unsigned j=0;j+n<=size;j++){
            if(!strncasecmp((const char*)buf+j,keys[i],n)){
                seen|=1u<<i;
                __android_log_print(ANDROID_LOG_INFO,"OriUnwind","Unity keyword=%s",keys[i]);
                break;
            }
        }
    }
}
static ANativeWindow *screen;
#ifdef ORI_RCPC_TRIAL
extern void ori_full_hd(void);
JNIEXPORT void JNICALL Java_com_poiopro_orinative_MainActivity_enableFullHD(JNIEnv *env,jclass cls){
    ori_full_hd();
}
#endif
static _Atomic unsigned sample_state, preview_enabled;
#ifdef ORI_RCPC_TRIAL
// Record the frame at PixelCopy request time. A delayed callback from the
// preceding scene must not arm the copy switch during a later transition.
static _Atomic unsigned pending_preview, last_color;
#endif
extern void oriGpuBytes(uint64_t *);
extern uint64_t oriCachedShaderBytes(void);
JNIEXPORT void JNICALL Java_com_poiopro_orinative_MainActivity_enablePreview(JNIEnv *env,jclass cls){
    atomic_store(&preview_enabled,1);
}
JNIEXPORT jlongArray JNICALL Java_com_poiopro_orinative_MainActivity_graphicsMemory(JNIEnv *env,jclass cls){
    uint64_t bytes[4]={0};
    oriGpuBytes(bytes);
    jlong values[9]={bytes[0]>>10,bytes[1]>>10,bytes[2]>>10,bytes[3]>>10,oriCachedShaderBytes()>>10,
                     atomic_load(&requested_level),atomic_load(&scene_bytes)>>10,
                     &ori_bc7_blocks?atomic_load(&ori_bc7_blocks):0,
                     __atomic_load_n(&keys_consumed,__ATOMIC_RELAXED)};
    jlongArray out=(*env)->NewLongArray(env,9);
    if(out)(*env)->SetLongArrayRegion(env,out,0,9,values);
    return out;
}
// Publish one consistent progress snapshot from the rendering thread.
static _Atomic uint64_t progress;
extern unsigned graphics_shaders;
#ifdef ORI_LOGIC_TRIAL
#include "startup_present.h"
int ori_loading_probe(unsigned shown,unsigned sync,unsigned flags){
    static int enabled=-1;
    static StartupPresent loading;
    if(enabled<0)enabled=getenv("ORI_STARTUP_PRESENT") && getenv("ORI_PGO_COMPARE")
        && getenv("ORI_FHD_POOL8");
    if(!enabled)return 0;
    int scene=atomic_load_explicit(&requested_level,memory_order_relaxed);
    unsigned color=atomic_load_explicit(&last_color,memory_order_relaxed);
    int probe=startup_probe(&loading,scene,shown,color,graphics_shaders,
        __atomic_load_n(&keys_consumed,__ATOMIC_RELAXED),sync,flags);
    if(loading.done || (probe && loading.probes==1))
        __android_log_print(ANDROID_LOG_INFO,"OriNative",
            "StartupPresent scene=%d shown=%u shaders=%u tests=%u done=%u",
            scene,shown,graphics_shaders,loading.probes,loading.done);
    if(loading.done)enabled=0;
    return probe;
}
#endif
JNIEXPORT jlong JNICALL Java_com_poiopro_orinative_MainActivity_loadingProgress(JNIEnv *env,jclass cls){
    uint64_t value=atomic_load(&progress);
#ifdef MANAGED_EH
    extern void stall_poll(unsigned);
    stall_poll((unsigned)value);
#endif
    return (jlong)value;
}
#if defined(MANAGED_EH) && defined(ORI_RCPC_TRIAL)
static void report_worker_cost(unsigned frame,const WorkerCost *m){
    unsigned count=m->error ? 0 : m->count;
    for(unsigned i=0;i<count;i++){
        const WorkerCostRow *r=&m->rows[i];
        __android_log_print(ANDROID_LOG_INFO,"OriPerf",
            "WorkerCost frame=%u id=%u tid=%u ticks=%" PRIu64 " switches=%u presents=%u",
            frame,r->id,r->tid,r->ticks,r->switches,r->presents);
    }
    __android_log_print(ANDROID_LOG_INFO,"OriPerf",
        "WorkerEnd frame=%u frames=%u ticks=%" PRIu64 " switches=%u rows=%u error=%u",
        frame,WORKER_WINDOW,m->error ? (uint64_t)0 : m->previous-m->start,m->switches,count,m->error);
}
#endif
#if defined(MANAGED_EH) && defined(ORI_RCPC_TRIAL)
static uint64_t diagnostic_ns(clockid_t clock){
    struct timespec t;
    if(clock_gettime(clock,&t))return 0;
    return (uint64_t)t.tv_sec*1000000000u+t.tv_nsec;
}
#ifdef ORI_LOGIC_TRIAL
#include "stream_hints.h"
#include "resource_trial.h"
#include "stage_meter.h"
unsigned ori_track_io;
static unsigned stream_started;
static struct {
    uint64_t bytes,read_ns,present_ns;
    unsigned calls,invalid;
} io;
uint64_t ori_stage_start(void){return diagnostic_ns(CLOCK_MONOTONIC);}
static uint64_t stage_elapsed(uint64_t start){
    uint64_t now=ori_stage_start();
    if(!start || now<start){io.invalid=1;return 0;}
    return now-start;
}
void ori_read_end(uint64_t start,uintptr_t next,unsigned left,unsigned copied){
    if(ori_track_io){
        io.read_ns+=stage_elapsed(start);
        io.bytes+=copied;
        io.calls++;
    }
    if(hint_page && copied>=16384 && left>=65536)offer_hint(next,left);
}
void ori_present_end(uint64_t start){io.present_ns+=stage_elapsed(start);}
static void stream_report(unsigned frame,int level,int meter){
    static int scene=-2;
    static unsigned sent;
    static uint64_t last;
    if(!stream_started){
        stream_started=1;
        resource_configure();
        const char *enable=getenv("ORI_STREAM_HINTS");
        int request=enable && !strcmp(enable,"1");
        int ok=request && start_hints();
        __android_log_print(ANDROID_LOG_INFO,"OriNative",
            "GuestLocal direct=1 stream=%d ready=%d timing=%d",request,ok,meter);
        scene=-2;
        sent=last=0;
    }
    resource_frame(frame,level,ori_logic_fast);
    int probing=resources.active && resources.timing;
    if(probing)meter=1;
    else if(ori_stage_enabled)stage_reset();
    ori_track_io=meter;
    int change=level!=scene;
    if(meter){
        uint64_t now=ori_stage_start();
        if(probing)stage_frame(frame,(unsigned)atomic_load_explicit(&ori_cpu_owner,memory_order_relaxed),1,now);
        if(change || (last && now>=last && now-last>=100000000u) || io.bytes>=1048576 || io.invalid)
            __android_log_print(ANDROID_LOG_INFO,"OriNative",
                "FrameIO frame=%u level=%d changed=%d wallUs=%" PRIu64 " reads=%u bytes=%" PRIu64
                " readUs=%" PRIu64 " presentUs=%" PRIu64 " invalid=%u",frame,level,change,
                last && now>=last?(now-last)/1000:0,io.calls,io.bytes,io.read_ns/1000,
                io.present_ns/1000,io.invalid);
        last=now;
        memset(&io,0,sizeof io);
    }
    if(hint_page && (change || (frame%120==0 && sent!=enqueued))){
        __android_log_print(ANDROID_LOG_INFO,"OriNative",
            "StreamHints frame=%u level=%d queued=%u ok=%u failed=%u dropped=%u",frame,level,
            enqueued,atomic_load(&hints.success),atomic_load(&hints.failed),dropped);
        sent=enqueued;
    }
    scene=level;
}
#endif
// Diagnostic only. Sample after presentation and before the reporting
// callbacks. CPU time belongs to the cooperative thread, not to the GPU.
static void check_slow_frame(unsigned frame,int level){
    static uint64_t previous_wall,previous_cpu;
    static unsigned previous_frame;
    static struct rusage prev;
    static int prev_ok;
    if(level<0){previous_frame=0;prev_ok=0;return;}
    struct rusage usage;
    int ok=getrusage(RUSAGE_THREAD,&usage)==0;
    uint64_t wall=diagnostic_ns(CLOCK_MONOTONIC);
    uint64_t cpu=diagnostic_ns(CLOCK_THREAD_CPUTIME_ID);
    WorkerSlice part=ori_worker_slice(frame,cpu/100);
    if(previous_frame && frame==previous_frame+1 && previous_wall && previous_cpu
       && wall>previous_wall && cpu>=previous_cpu && wall-previous_wall>=130000000ull){
        int valid=ok && prev_ok;
        __android_log_print(ANDROID_LOG_INFO,"OriPerf",
            "SlowFrame frame=%u endNs=%" PRIu64 " wallUs=%" PRIu64 " cpuUs=%" PRIu64 " cpu=%d"
            " minor=%ld major=%ld voluntary=%ld forced=%ld"
            " logicUs=%" PRId64 " renderUs=%" PRId64 " otherUs=%" PRId64,
            frame,wall,(wall-previous_wall)/1000,(cpu-previous_cpu)/1000,sched_getcpu(),
            valid?(long)(usage.ru_minflt-prev.ru_minflt):-1L,
            valid?(long)(usage.ru_majflt-prev.ru_majflt):-1L,
            valid?(long)(usage.ru_nvcsw-prev.ru_nvcsw):-1L,
            valid?(long)(usage.ru_nivcsw-prev.ru_nivcsw):-1L,
            part.valid?(int64_t)(part.logic/10):-1,
            part.valid?(int64_t)(part.render/10):-1,
            part.valid?(int64_t)(part.other/10):-1);
    }
    if(ok)prev=usage;
    prev_ok=ok;
    previous_wall=wall;
    previous_cpu=cpu;
    previous_frame=frame;
}
#endif
#ifdef ORI_APA
#include <android/trace.h>
void ori_trace_switch(unsigned id){
    if(!ATrace_isEnabled())return;
    ATrace_beginSection(id==0?"Ori/switch/logic":id==11?"Ori/switch/render":"Ori/switch/other");
    ATrace_endSection();
}
#endif
#ifdef ORI_PGO_TRAIN
#include <unistd.h>
extern void __llvm_profile_set_filename(const char *);
extern int __llvm_profile_write_file(void);
static void train_frame(int level){
    static unsigned frames;
    if(level!=299 || !(ori_logic_mask&2048u) || frames>=1200)return;
    ++frames;
    if(frames!=60 && frames!=360 && frames!=720 && frames!=1200)return;
    const char *dir=getenv("ORI_PGO_DIR");
    // LLVM counters accumulate. Each snapshot needs a distinct stable filename.
    static char paths[4][1024];
    char *path=paths[frames==60?0:frames==360?1:frames==720?2:3];
    if(!dir)return;
    int n=frames==1200 ? snprintf(path,sizeof paths[0],"%s/ori-056-%d.profraw",dir,getpid())
        : snprintf(path,sizeof paths[0],"%s/ori-056-%d.partial-%u.profraw",dir,getpid(),frames);
    if(n<=0 || (size_t)n>=sizeof paths[0])return;
    __llvm_profile_set_filename(path);
    int rc=__llvm_profile_write_file();
    if(frames==1200)
        __android_log_print(ANDROID_LOG_INFO,"OriNative","PGO write=%d pid=%d",rc,getpid());
    else
        __android_log_print(ANDROID_LOG_INFO,"OriNative","PGO snapshot=%u rc=%d pid=%d",frames,rc,getpid());
}
#endif
#if defined(ORI_PGO_TRAIN) || defined(ORI_PGO_USE)
// One title rest before loading the save. Only the Unity worker waits.
// The Activity continues to sample the battery and service the UI thread.
static _Atomic int title_rest;
JNIEXPORT jboolean JNICALL Java_com_poiopro_orinative_MainActivity_pgoTitleWaiting(JNIEnv *env,jclass cls){
    return atomic_load(&title_rest)==-1;
}
JNIEXPORT void JNICALL Java_com_poiopro_orinative_MainActivity_resumePgoTitle(JNIEnv *env,jclass cls,jint tenths){
    int waiting=-1;
    if(tenths>0 && tenths<=389)atomic_compare_exchange_strong(&title_rest,&waiting,tenths);
}
JNIEXPORT jboolean JNICALL Java_com_poiopro_orinative_MainActivity_replacePgoSurface(
        JNIEnv *env,jclass cls,jobject next){
#ifdef ORI_TITLE_WINDOW
    extern int ori_resume_window(ANativeWindow*,ANativeWindow*);
    if(!next || !screen || atomic_load(&title_rest)!=-1 ||
       !getenv("ORI_PGO_SCREEN_REST") || !getenv("ORI_FHD_POOL8"))return JNI_FALSE;
    ANativeWindow *target=ANativeWindow_fromSurface(env,next);
    if(!target)return JNI_FALSE;
    int ok=!ANativeWindow_setBuffersGeometry(target,1920,1080,0) &&
           ori_resume_window(screen,target);
    ANativeWindow_release(target);
    return ok?JNI_TRUE:JNI_FALSE;
#else
    return JNI_FALSE;
#endif
}
static void cool_title(unsigned frame,unsigned color){
    static unsigned arrival;
    static int done;
    if(done)return;
    if(!arrival){
        if(!getenv("ORI_PGO_COOL_TITLE") || !(getenv("ORI_PGO_DIR") || getenv("ORI_PGO_COMPARE"))){
            done=1;
            return;
        }
        arrival=frame;
    }
    if(frame-arrival<100 || color<=arrival || color>frame || frame-color>120)return;
    done=1;
    atomic_store(&title_rest,-1);
    __android_log_print(ANDROID_LOG_INFO,"OriNative","PgoRest begin frame=%u",frame);
    const struct timespec tick={0,250000000};
    // Full HD heats up more during startup. Extend only the opt-in paired
    // title wait, preserving the same early-resume temperature and workload.
    const int pair1080=getenv("ORI_PGO_COMPARE") && getenv("ORI_FHD_POOL8");
    const unsigned max_ticks = pair1080 ? 24u * 60 * 4 : 12u * 60 * 4;
    // A manually locked screen must never resume on a timer. The explicit
    // screen-rest trial requires a foreground, unlocked, valid surface and
    // cool battery. The host cancels the trial if the user does not return.
    const int screen_rest=pair1080 && getenv("ORI_PGO_SCREEN_REST");
    unsigned n=0;
    while((n<max_ticks || screen_rest) && atomic_load(&title_rest)==-1){
        nanosleep(&tick,NULL);
        ++n;
    }
    int tenths=atomic_exchange(&title_rest,0);
    __android_log_print(ANDROID_LOG_INFO,"OriNative","PgoRest end frame=%u ticks=%u battery=%d",frame,n,tenths);
}
#endif
void inspect_frame(unsigned number){
#ifdef MANAGED_EH
    extern void cpu_cost_frame(unsigned);
    cpu_cost_frame(number);
#ifdef ORI_RCPC_TRIAL
    extern void ori_trial_frame(unsigned,int,unsigned);
    int level=atomic_load_explicit(&requested_level,memory_order_relaxed);
    unsigned color=atomic_load_explicit(&last_color,memory_order_relaxed);
#if defined(ORI_PGO_TRAIN) || defined(ORI_PGO_USE)
    if(level==8)cool_title(number,color);
#endif
#ifdef ORI_PGO_TRAIN
    train_frame(level);
#endif
#ifdef ORI_APA
    ATrace_beginSection(level==299?"Ori/299/frame checks":"Ori/loading/frame checks");
#endif
    ori_trial_frame(number,level,color);
#ifdef ORI_NATIVE_JOBS
    ori_schedule_frame(number,level,color,ori_rcpc_enabled());
#ifdef ORI_LOGIC_TRIAL
    ori_logic_frame(number,level,color,ori_rcpc_enabled(),
                    atomic_load_explicit(&ori_cpu_owner,memory_order_relaxed));
#endif
#ifdef ORI_SPLIT_TRIAL
    extern void ori_split_frame(unsigned,int,unsigned,unsigned);
    ori_split_frame(number,level,color,ori_rcpc_enabled());
#endif
#ifdef ORI_DUAL_TRIAL
    extern void ori_dual_frame(unsigned,int,unsigned,unsigned);
    ori_dual_frame(number,level,color,ori_rcpc_enabled());
#endif
#endif
    static int worker_cost_enabled=-1;
    if(worker_cost_enabled<0){
        const char *option=getenv("ORI_WORKER_COST");
        worker_cost_enabled=option && !strcmp(option,"1");
        if(worker_cost_enabled)__android_log_print(ANDROID_LOG_INFO,"OriPerf","WorkerTimer enabled=1");
    }
#ifdef ORI_LOGIC_TRIAL
    stream_report(number,level,worker_cost_enabled);
#endif
    if(worker_cost_enabled){
        check_slow_frame(number,level);
        ori_worker_frame(number,level,color,report_worker_cost);
    }
#ifdef ORI_APA
    ATrace_endSection();
#endif
#endif
#endif
    uint64_t total=0;
    for(unsigned i=0;i<SCENE_COUNT;i++){
        unsigned bytes=scene_read[i];
        total+=bytes;
#ifdef MANAGED_EH
        // The guest thread owns these counters. Report each first positive read
        // once, without collecting file names, contents or profile data.
        static uint64_t seen[SCENE_WORDS];
        if(bytes && !(seen[i/SCENE_WORD_BITS]&scene_bit(i))){
            seen[i/SCENE_WORD_BITS]|=scene_bit(i);
            __android_log_print(ANDROID_LOG_INFO,"OriAssets","Read frame=%u slot=%u bytes=%u",number,i,bytes);
        }
#endif
    }
    atomic_store(&scene_bytes,total);
    atomic_store(&progress,((uint64_t)graphics_shaders<<32)|number);
    // An offscreen ImageReader has its own listener and never calls PixelCopy.
    if(!atomic_load(&preview_enabled))return;
    int during_load=number>=4248 && number<=4300 && (number%4)==0 || (number>4300 && number<=4600 && number%16==0);
    if(!during_load && number!=1 && number!=20 && number%100!=0)return;
    atomic_store(&sample_state,1);
    // Once the foreground app sees color, let PixelCopy sample asynchronously.
    if(atomic_load(&preview_enabled)>1)return;
    for(int i=0;i<100 && atomic_load(&sample_state)==1;i++) usleep(10000);
}
JNIEXPORT jboolean JNICALL Java_com_poiopro_orinative_MainActivity_previewReady(JNIEnv *env,jclass cls){
    if (atomic_load(&sample_state)!=1) return JNI_FALSE;
#ifdef ORI_RCPC_TRIAL
    atomic_store(&pending_preview,(unsigned)atomic_load(&progress));
#endif
    return JNI_TRUE;
}
JNIEXPORT void JNICALL Java_com_poiopro_orinative_MainActivity_previewDone(JNIEnv *env,jclass cls,jboolean hasColor){
#ifdef ORI_RCPC_TRIAL
    atomic_store(&last_color,hasColor ? atomic_load(&pending_preview) : 0);
#endif
    if(hasColor)atomic_store(&preview_enabled,2);
    atomic_store(&sample_state,2);
}
_Static_assert(sizeof(expected_sizes)/sizeof(expected_sizes[0])==SCENE_COUNT,"scene index mismatch");
extern unsigned caught_exceptions;
JNIEXPORT jint JNICALL Java_com_poiopro_orinative_MainActivity_exceptionsHandled(JNIEnv *env,jclass cls){
    return caught_exceptions;
}
extern char guest_debug[1024];
JNIEXPORT jstring JNICALL Java_com_poiopro_orinative_MainActivity_errorDetail(JNIEnv *env,jclass cls){
    char detail[256];
    unsigned n=0;
    while(n<sizeof(detail)-1 && guest_debug[n]){
        unsigned char ch=guest_debug[n];
        detail[n++]=ch>=32 && ch<127?ch:' ';
    }
    detail[n]=0;
    return (*env)->NewStringUTF(env,detail);
}
extern unsigned graphics_presents,graphics_draws,graphics_failed,graphics_shaders;
void *guest_surface(unsigned width,unsigned height) {
    if(!screen || width>4096 || height>4096) return NULL;
    if(width && height && ANativeWindow_setBuffersGeometry(screen,width,height,0)) return NULL;
    __android_log_print(ANDROID_LOG_INFO,"OriNative","GuestSurface request=%ux%u",width,height);
    return screen;
}
JNIEXPORT void JNICALL Java_com_poiopro_orinative_MainActivity_closeDisplay(JNIEnv *env,jclass cls) {
#ifdef ORI_NATIVE_JOBS
#ifdef ORI_LOGIC_TRIAL
    stage_reset();
    resource_stop();
    stop_hints();
    ori_track_io=stream_started=0;
    memset(&io,0,sizeof io);
    ori_logic_reset();
#endif
    ori_schedule_stop();
#endif
    for(int i=0;i<SCENE_COUNT;i++) if(scene_inputs[i]) {
        munmap((void*)scene_inputs[i],scene_sizes[i]);
        scene_inputs[i]=NULL;
        memset(windows_by_scene+i,0,sizeof(SceneWindow));
    }
    atomic_store(&preview_enabled,0);
#ifdef ORI_TITLE_WINDOW
    extern void ori_release_window(void);
    ori_release_window();
#endif
    if(screen) ANativeWindow_release(screen);
    screen=NULL;
}
JNIEXPORT jboolean JNICALL Java_com_poiopro_orinative_MainActivity_attachDisplay(
    JNIEnv *env,jclass cls,jobject surface,jintArray descriptors) {
    if(screen || !surface || !descriptors || (*env)->GetArrayLength(env,descriptors)!=SCENE_COUNT) return JNI_FALSE;
    screen=ANativeWindow_fromSurface(env,surface);
    if(!screen) return JNI_FALSE;
    jint fd[SCENE_COUNT];(*env)->GetIntArrayRegion(env,descriptors,0,SCENE_COUNT,fd);
    for(int i=0;i<SCENE_COUNT;i++) if(fd[i]>=0){
        struct stat st;
        if(fstat(fd[i],&st) || st.st_size!=expected_sizes[i]) goto fail;
        const int adjust=has_mips(i);
        int access=PROT_READ | (adjust?PROT_WRITE:0);
        void *base=mmap(NULL,st.st_size,access,MAP_PRIVATE,fd[i],0);
        if(base==MAP_FAILED) goto fail;
        scene_inputs[i]=base;scene_sizes[i]=st.st_size;
        if(adjust){
            int fields=select_mips(i,base,st.st_size);
            if(fields<=0 || mprotect(base,st.st_size,PROT_READ)!=0) goto fail;
            for(unsigned j=0;j<sizeof(mip_fields)/sizeof(*mip_fields);j++)
                if(mip_fields[j].id==i)preserve_scene_tile(i,mip_fields[j].offset);
            __android_log_print(ANDROID_LOG_INFO,"OriTextures","Atlas slot=%d textures=%d preload=512 other=1024",i,fields/6);
        }
    }
    return JNI_TRUE;
fail:
    Java_com_poiopro_orinative_MainActivity_closeDisplay(env,cls);
    return JNI_FALSE;
}
JNIEXPORT jlongArray JNICALL Java_com_poiopro_orinative_MainActivity_counts(JNIEnv *env,jclass cls) {
    enum { total=4+SCENE_WORDS+SCENE_COUNT };
    jlong counters[total]={graphics_presents,graphics_draws,graphics_shaders,graphics_failed};
    for(int i=0;i<SCENE_WORDS;i++) counters[4+i]=scene_queries[i];
    for(int i=0;i<SCENE_COUNT;i++) counters[4+SCENE_WORDS+i]=scene_read[i];
    jlongArray result=(*env)->NewLongArray(env,total);
    if(result) (*env)->SetLongArrayRegion(env,result,0,total,counters);
    return result;
}
