#include "boot.h"
#include <inttypes.h>
#include <setjmp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <time.h>
#include <unistd.h>
#include <vulkan/vulkan.h>
#include "tables.h"

#if defined(FAST_PROBE) || defined(MANAGED_EH)
#include "eh_probe.h"
#ifdef MANAGED_EH
#include "managed/stall.h"
#include <android/log.h>
#endif
#endif
#ifdef FAST_PROBE
#include "probe_surface.h"
#include "scene.h"
extern unsigned graphics_draws,graphics_shaders,graphics_calls;
#include <dlfcn.h>
static void progress_note(const char *message){
    static int (*log)(int,const char*,const char*);
    static int checked;
    if(!checked){
        checked=1;
        void *lib=dlopen("liblog.so",RTLD_NOW);
        if(lib)log=dlsym(lib,"__android_log_write");
    }
    if(log)log(4,"OriProgress",message);
}
void inspect_frame(unsigned number){
    if(number==1 || number%20==0){
        char note[200];
        snprintf(note,sizeof note,"frame=%u draws=%u shaders=%u lit=%u varied=%u queries=%" PRIx64,
                 number,graphics_draws,graphics_shaders,__atomic_load_n(&frames_lit,__ATOMIC_ACQUIRE),
                 __atomic_load_n(&frames_varied,__ATOMIC_ACQUIRE),scene_queries[0]);
        progress_note(note);
    }
    if(number<=10 || number%10==0)
        fprintf(stderr,"Presented %u draws=%u calls=%u shaders=%u received=%u nonblack=%u varied=%u\n",
            number,graphics_draws,graphics_calls,graphics_shaders,
            __atomic_load_n(&frame_count,__ATOMIC_ACQUIRE),
            __atomic_load_n(&frames_lit,__ATOMIC_ACQUIRE),
            __atomic_load_n(&frames_varied,__ATOMIC_ACQUIRE));
}
void trace_registers(CPU *c) {
    fprintf(stderr,"CPU regs");
    for(unsigned i=0;i<16;i++) fprintf(stderr," %llx",(unsigned long long)(&c->rax)[i]);
    fprintf(stderr," fn %llx\n",(unsigned long long)c->fn);
}
void host_lookup(const char *op,uint64_t p,int wide) {
    char name[320]={0};
    if(p) for(int i=0;i<319;i++) {
        unsigned n=wide?((const uint16_t*)p)[i]:((const unsigned char*)p)[i];
        if(!n)break;
        name[i]=n<128?n:'?';
    }
    fprintf(stderr,"Lookup %s %s\n",op,name);
}
#endif
static jmp_buf checkpoint;
static char line[1024];
static unsigned status;

_Noreturn void boot_stop(unsigned code,const char *detail,uint64_t at,uint64_t extra) {
    status=code;
    snprintf(line,sizeof(line),"%u|%s|0x%" PRIx64 "|0x%" PRIx64,code,detail,at,extra);
#ifdef MANAGED_EH
    __android_log_print(ANDROID_LOG_INFO,"OriUnwind","guest stop code=%u reason=%.96s at=%" PRIx64 " extra=%" PRIx64,
        code,detail,at,extra);
#endif
    longjmp(checkpoint,1);
}
static void graphics(void) {
    char *out=line+strlen(line);
    size_t left=sizeof(line)-strlen(line);
    VkInstanceCreateInfo init={.sType=VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
    VkInstance instance=VK_NULL_HANDLE;
    VkResult result=vkCreateInstance(&init,NULL,&instance);
    if(result!=VK_SUCCESS) {snprintf(out,left,"|VK error %d",result); return;}
    VkPhysicalDevice gpu;
    uint32_t count=1;
    result=vkEnumeratePhysicalDevices(instance,&count,&gpu);
    if(count && (result==VK_SUCCESS || result==VK_INCOMPLETE)) {
        VkPhysicalDeviceProperties props;
        vkGetPhysicalDeviceProperties(gpu,&props);
        uint32_t ver=props.apiVersion,n=0;
        int tf=0,swap=0;
        if(vkEnumerateDeviceExtensionProperties(gpu,NULL,&n,NULL)==VK_SUCCESS && n>0) {
            VkExtensionProperties *ext=calloc(n,sizeof(*ext));
            if(ext && vkEnumerateDeviceExtensionProperties(gpu,NULL,&n,ext)==VK_SUCCESS) {
                for(uint32_t i=0;i<n;i++) {
                    if(!strcmp(ext[i].extensionName,"VK_EXT_transform_feedback")) tf=1;
                    if(!strcmp(ext[i].extensionName,"VK_KHR_swapchain")) swap=1;
                }
            }
            free(ext);
        }
        snprintf(out,left,"|%s|%u.%u.%u|%d|%d",props.deviceName,VK_VERSION_MAJOR(ver),
                 VK_VERSION_MINOR(ver),VK_VERSION_PATCH(ver),tf,swap);
    } else snprintf(out,left,"|No Vulkan device");
    vkDestroyInstance(instance,NULL);
}

// Both front ends verify the Steam build before calling this single-use bootstrap.
// Request an ordinary mapping hint. Never replace an existing mapping on the phone.
static void start(const unsigned char *data,size_t size) {
    void *dest=(void *)(uintptr_t)gimage_base;
    void *mapped=mmap(dest,gimage_size,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if(mapped!=dest) {
        if(mapped!=MAP_FAILED) munmap(mapped,gimage_size);
        snprintf(line,sizeof(line),"6|Address unavailable|0|0");
        status=BAD_STATE;
        return;
    }
    struct timespec wall,mono;
    clock_gettime(CLOCK_REALTIME,&wall);
    clock_gettime(CLOCK_MONOTONIC,&mono);
    Platform platform={ (wall.tv_sec+11644473600ULL)*10000000ULL+wall.tv_nsec/100,
                        mono.tv_sec*1000000000ULL+mono.tv_nsec,getpid(),gettid() };
#ifdef MANAGED_EH
    stall_start();
#endif
    if(!setjmp(checkpoint)) boot_start(data,size,&platform);
#ifdef MANAGED_EH
    stall_stop();
    // Drop the presenter's live Vulkan objects before probing with a second instance.
    extern void release_graphics(void);
    release_graphics();
#endif
    munmap(mapped,gimage_size);
    graphics();
}
#ifdef LOAD_UNITY
#include "layout.h"
#include "assembly.h"
#include "settings.h"
#include "engine_files.h"
extern const unsigned char *engine_inputs[ENGINE_COUNT];
extern unsigned engine_read[ENGINE_COUNT];
#include <sys/stat.h>
static int map_metadata(int fd) {
    struct stat st;
    if(fstat(fd,&st) || st.st_size!=METADATA_SIZE) return 76;
    void *base=(void *)(uintptr_t)METADATA_BASE;
    void *p=mmap(base,METADATA_SIZE,PROT_READ,MAP_PRIVATE,fd,0);
    if(p==base) return 0;
    if(p!=MAP_FAILED) munmap(p,METADATA_SIZE);
    return 77;
}
extern const GModule gmod_unityplayer;
extern const GModule gmod_gameassembly;
void host_random(void *dest,size_t len) { arc4random_buf(dest,len); }
int local_bias(void) {
    time_t now=time(NULL);
    struct tm zone;
    if(!localtime_r(&now,&zone))return 0;
    return -zone.tm_gmtoff/60;
}
void calendar_time(uint16_t *out,int local) {
    struct timespec now;
    struct tm t={0};
    clock_gettime(CLOCK_REALTIME,&now);
    if(local) localtime_r(&now.tv_sec,&t);
    else gmtime_r(&now.tv_sec,&t);
    uint16_t fields[]={t.tm_year+1900,t.tm_mon+1,t.tm_wday,t.tm_mday,t.tm_hour,t.tm_min,t.tm_sec,now.tv_nsec/1000000};
    memcpy(out,fields,sizeof fields);
}
#ifdef MANAGED_EH
void cpu_cost_frame(unsigned frame){
    cpu_samples_frame(frame);
    CpuCost total;
    if(cost_window(&cpu_cost,frame,&total))
        __android_log_print(ANDROID_LOG_INFO,"OriUnwind",
            "CpuCost frame=%u frames=120 eh=%u skipped=%u ehCpuUs=%" PRIu64
            " sleeps=%u interrupted=%u sleepUs=%" PRIu64 " requestedUs=%" PRIu64,
            frame,total.measured,total.skipped,total.eh_ticks/10,
            total.sleeps,total.interrupted,total.sleep_ns/1000,total.requested_ns/1000);
}
#endif
void host_delay(uint64_t ns) {
    struct timespec time={ns/1000000000ull,ns%1000000000ull};
#ifdef MANAGED_EH
    uint64_t start=host_ticks();
    int rc=nanosleep(&time,NULL);
    cost_sleep(&cpu_cost,ns,start,host_ticks(),rc);
#else
    nanosleep(&time,NULL);
#endif
}
uint64_t host_ticks(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC,&t);
    return t.tv_sec*1000000000ull+t.tv_nsec;
}
#ifdef MANAGED_EH
#include "arena_cache.h"
#endif
uintptr_t host_heap(size_t size){
    void *p=mmap(NULL,size,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS|MAP_NORESERVE,-1,0);
#ifdef MANAGED_EH
    if(p!=MAP_FAILED){
        size_t bytes=size<(2ull<<30)?size:(2ull<<30);
        int cached=back_arena(p,bytes,getenv("ORI_ARENA_CACHE_DIR"));
        __android_log_print(ANDROID_LOG_INFO,"OriNative","Heap cache %zu",cached?bytes:0);
    }
#endif
    return p==MAP_FAILED?0:(uintptr_t)p;
}
// After a successful discard, whole
// pages read as zero without becoming resident until the next write.
int host_clear_pages(uintptr_t address,size_t size){
    long page=sysconf(_SC_PAGESIZE);
    if(page<=0 || (page&(page-1)) || size>(UINTPTR_MAX-address) || size<(size_t)page)return 0;
    uintptr_t mask=(uintptr_t)page-1,end=address+size;
    uintptr_t lo=(address+mask)&~mask,hi=end&~mask;
    if(hi<=lo)return 0;
#ifdef MANAGED_EH
    if(!zero_pages(lo,hi))return 0;
#else
    if(madvise((void *)lo,hi-lo,MADV_DONTNEED)!=0)return 0;
#endif
    memset((void *)address,0,lo-address);
    memset((void *)hi,0,end-hi);
    return 1;
}
uintptr_t host_reservation(size_t size){
    // Leave the range inaccessible until the guest commits each data page.
    void *p=mmap(NULL,size+65536,PROT_NONE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if(p==MAP_FAILED)return 0;
    uintptr_t raw=(uintptr_t)p,base=(raw+65535)&~65535ull;
    if(base!=raw)munmap(p,base-raw);
    munmap((void*)(base+size),65536-(base-raw));
    return base;
}
void host_reset_worker(unsigned id,void *guest,size_t guest_size,void *native,size_t native_size){
    // Both stacks are private, page aligned and separated by a protected guard.
    if(madvise(guest,guest_size,MADV_DONTNEED))memset(guest,0,guest_size);
    if(madvise(native,native_size,MADV_DONTNEED))memset(native,0,native_size);
#if defined(FAST_PROBE) || defined(MANAGED_EH)
    if(id<EH_WORKERS)depths[id]=0;
#endif
}
int host_pages(uintptr_t address, size_t size, unsigned mode) {
    if (sysconf(_SC_PAGESIZE)!=4096) return -1;
    int prot=mode==1 ? PROT_NONE : mode==2 ? PROT_READ : PROT_READ|PROT_WRITE;
    return mprotect((void *)address,size,prot);
}
int host_usage_100ns(uint64_t *user,uint64_t *system) {
    struct rusage u;
    if(getrusage(RUSAGE_THREAD,&u))return 0;
    *user=(uint64_t)u.ru_utime.tv_sec*10000000ull+u.ru_utime.tv_usec*10ull;
    *system=(uint64_t)u.ru_stime.tv_sec*10000000ull+u.ru_stime.tv_usec*10ull;
    return 1;
}
uint64_t thread_clock_100ns(void) {
    struct timespec cpu;
    if (clock_gettime(CLOCK_THREAD_CPUTIME_ID,&cpu)) return 0;
    return cpu.tv_sec*10000000ull+cpu.tv_nsec/100;
}
static int map_module(FILE *fp,const GModule *m,long expected) {
    if(!fp || fseek(fp,0,SEEK_END) || ftell(fp)!=expected) return 73;
    void *start=(void *)(uintptr_t)m->base;
    void *p=mmap(start,m->size,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if(p!=start) {
        if(p!=MAP_FAILED) munmap(p,m->size);
        return 72;
    }
    rewind(fp);
    if(fread(p,1,1024,fp)!=1024) { munmap(p,m->size); return 74; }
    for(int i=0;i<m->nsections;i++) {
        GSection s=m->sections[i];
        size_t n=s.fsize<s.vsize?s.fsize:s.vsize;
        if(s.va-m->base>=m->size || n>m->size-(s.va-m->base) ||
           fseek(fp,s.fo,SEEK_SET) || fread((void *)(uintptr_t)s.va,1,n,fp)!=n) {
            munmap(p,m->size);
            return 75;
        }
    }
    return 0;
}
static void release_modules(void) {
    munmap((void *)(uintptr_t)gmod_unityplayer.base,gmod_unityplayer.size);
    munmap((void *)(uintptr_t)gmod_gameassembly.base,gmod_gameassembly.size);
}
extern unsigned graphics_level,graphics_objects,graphics_shaders,graphics_failed,graphics_draws;
static void format_gpu(char* text,size_t capacity) {
    snprintf(text,capacity,"level=%x objects=%u shaders=%u failed=%u draws=%u",
        graphics_level,graphics_objects,graphics_shaders,graphics_failed,graphics_draws);
}
static void record_unity(void) {
    extern unsigned metadata_views,metadata_bytes,runtime_result,worker_count,worker_runs,worker_switches;
    extern unsigned init_started, init_finished, unity_entered;
    size_t used=strlen(line);
    extern unsigned indirect_returned, checkpoint_returned;
    extern uint32_t engine_trace[131072];
    uint64_t fingerprint=14695981039346656037ull;
    for(unsigned i=0;i<indirect_returned && i<131072;i++)
        fingerprint=(fingerprint^engine_trace[i])*1099511628211ull;
    extern unsigned settings_bytes,settings_queries,config_opens,config_bytes,message_count,info_bytes;
    extern unsigned assembly_entered,assembly_attached,assembly_relocs,assembly_symbols;
    extern unsigned internal_returns,runtime_started,runtime_returned,assembly_returns,locale_requests;
    extern uint64_t assembly_fingerprint;
    snprintf(line+used,sizeof(line)-used,"|%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%" PRIu64 ",%u,%u,%u,%u,%u,%u,%u|%016" PRIx64 "|%u|%u|%u|%u|%u",
             settings_queries,config_opens,config_bytes,message_count,info_bytes,
             assembly_entered,assembly_attached,assembly_relocs,assembly_symbols,
             internal_returns,runtime_started,runtime_returned,assembly_returns,locale_requests,assembly_fingerprint,
             metadata_views,metadata_bytes,runtime_result,worker_count,worker_runs,worker_switches,settings_bytes,
             fingerprint,indirect_returned,checkpoint_returned,
             unity_entered,init_started,init_finished);
    munmap((void *)(uintptr_t)METADATA_BASE,METADATA_SIZE);
#ifndef MANAGED_EH
    extern void release_graphics(void);
    release_graphics();
#endif
    release_modules();
}
#endif
#ifdef BOOT_CLI
int main(int argc,char **argv) {
#ifdef LOAD_UNITY
    extern unsigned allow_guest_dx,dx_stats[8];
#ifdef FAST_PROBE
    allow_guest_dx=1;
#else
    allow_guest_dx=getenv("ORI_GUEST_DX")!=NULL;
#endif
#ifdef FAST_PROBE
    int scene_count=argc-6-ENGINE_COUNT;
    if(scene_count<0 || scene_count>SCENE_COUNT) return 64;
    for(int i=0;i<scene_count;i++){
        if(!strcmp(argv[6+ENGINE_COUNT+i],"-")) continue;
        FILE *src=fopen(argv[6+ENGINE_COUNT+i],"rb");
        struct stat st;
        if(!src || fstat(fileno(src),&st) || st.st_size<=0 || st.st_size>UINT32_MAX) return 82;
        void *map=mmap(NULL,st.st_size,PROT_READ,MAP_PRIVATE,fileno(src),0);
        fclose(src);
        if(map==MAP_FAILED) return 83;
        scene_inputs[i]=map;scene_sizes[i]=st.st_size;
    }
#else
    if(argc!=6+ENGINE_COUNT) return 64;
#endif
    for(unsigned i=0;i<ENGINE_COUNT;i++) {
        FILE *src=fopen(argv[6+i],"rb");
        struct stat stat;
        if(!src || fstat(fileno(src),&stat) || stat.st_size!=engine_files[i].size) return 80;
        void *map=mmap(NULL,engine_files[i].size,PROT_READ,MAP_PRIVATE,fileno(src),0);
        fclose(src);
        if(map==MAP_FAILED) return 81;
        engine_inputs[i]=map;
    }
    extern const unsigned char *settings_input;
    if(argc>=6) {
        FILE *settings=fopen(argv[5],"rb");
        struct stat st;
        if(!settings || fstat(fileno(settings),&st) || st.st_size!=SETTINGS_SIZE) return 78;
        void *p=mmap(NULL,SETTINGS_SIZE,PROT_READ,MAP_PRIVATE,fileno(settings),0);
        fclose(settings);
        if(p==MAP_FAILED) return 79;
        settings_input=p;
    }
    FILE *dll=fopen(argv[2],"rb");
    if(!dll) return 66;
    int err=map_module(dll,&gmod_unityplayer,UNITY_FILE_SIZE);
    fclose(dll);
    if(err) return err;
    dll=fopen(argv[3],"rb");
    if(!dll) return 66;
    err=map_module(dll,&gmod_gameassembly,ASSEMBLY_FILE_SIZE);
    fclose(dll);
    if(err) return err;
    FILE *meta=fopen(argv[4],"rb");
    if(!meta) return 66;
    err=map_metadata(fileno(meta));
    fclose(meta);
    if(err) return err;
#else
    if(argc!=2) return 64;
#endif
    FILE *input=fopen(argv[1],"rb");
    if(!input) return 66;
    unsigned char *buf=malloc(IMAGE_BYTES+1);
    if(!buf) return 70;
    size_t n=fread(buf,1,IMAGE_BYTES+1,input);
    fclose(input);
    start(buf,n);
    free(buf);
#ifdef LOAD_UNITY
    record_unity();
#ifdef FAST_PROBE
    extern uint64_t last_args[4];
    extern unsigned log_size;
    extern unsigned char engine_log[];
    extern char last_lookup[260],load_names[512];
    printf("Scene requests=%" PRIx64,scene_queries[0]);
    for(int i=1;i<SCENE_WORDS;i++) printf(",%" PRIx64,scene_queries[i]);
    printf(" read=");
    for(int i=0;i<SCENE_COUNT;i++) printf("%s%u",i?",":"",scene_read[i]);
    printf("\n");
    for(int i=0;i<scene_count;i++) if(scene_inputs[i]) munmap((void*)scene_inputs[i],scene_sizes[i]);

    extern char guest_debug[1024];
    extern uint32_t guest_callers[64];
    for(unsigned i=0;i<64 && guest_callers[i];i++) printf(" %x",guest_callers[i]);
    if(*guest_debug) printf("Guest diagnostic %.1023s\n",guest_debug);
    extern unsigned char console_tail[2048];
    extern unsigned console_length;
    if(console_length) fwrite(console_tail,1,console_length,stdout);
    if(log_size) fwrite(engine_log,1,log_size,stdout);
    printf("\nLookup %.259s, args %llx %llx %llx %llx\n",last_lookup,
        (unsigned long long)last_args[0],(unsigned long long)last_args[1],
        (unsigned long long)last_args[2],(unsigned long long)last_args[3]);
#endif
    extern unsigned dx_attempts,dx_requests[16][6];
    extern unsigned graphics_calls,graphics_objects;
    extern uint32_t graphics_recent[16];
    if(allow_guest_dx) {
        char summary[180];format_gpu(summary,sizeof summary);
        printf("GPU %s\n",summary);
#ifdef FAST_PROBE
        extern unsigned graphics_presents;
        printf("Presents=%u frames=%u\n",graphics_presents,__atomic_load_n(&frame_count,__ATOMIC_ACQUIRE));
        close_queue();
        printf("Frame samples: nonblack=%u varied=%u first=%08x\n",frames_lit,frames_varied,frame_pixel);
#endif
        printf("Bridge calls=%u objects=%u tail=",graphics_calls,graphics_objects);
        for(unsigned i=graphics_calls>16?graphics_calls-16:0;i<graphics_calls;i++) printf(" %x",graphics_recent[i%16]);
        printf("\n");
    }
    if(allow_guest_dx) for(unsigned i=0;i<dx_attempts;i++) printf("Attempt #%u hr=%x count=%u levels=%x,%x,%x,%x\n",
        i+1,dx_requests[i][0],dx_requests[i][1],dx_requests[i][2],dx_requests[i][3],
        dx_requests[i][4],dx_requests[i][5]);
    if(allow_guest_dx) printf("DXGI factories=%u adapters=%u outputs=%u level=%x flags=%x driver=%u hr=%x\n",
        dx_stats[1],dx_stats[2],dx_stats[3],dx_stats[4],dx_stats[5],dx_stats[6],dx_stats[7]);
    for(unsigned i=0;i<ENGINE_COUNT;i++){
        if(allow_guest_dx) printf("Engine file %u read=%u\n",i,engine_read[i]);
        munmap((void*)engine_inputs[i],engine_files[i].size);
    }
    if(settings_input) {
        extern unsigned settings_bytes;
#ifdef FAST_PROBE
        printf("Settings read: %u bytes\n",settings_bytes);
#endif
        munmap((void *)settings_input,SETTINGS_SIZE);
    }
#ifndef FAST_PROBE
    extern uint32_t engine_trace[131072];
    extern unsigned indirect_returned;
    for(unsigned i=0;i<indirect_returned && i<131072;i++) printf("%x ",engine_trace[i]);
    puts("");
#endif
#endif
    puts(line);
    return status==REACHED_UNITY ? 0 : 1;
}
#else
#include <jni.h>
#ifdef LOAD_UNITY
JNIEXPORT jstring JNICALL Java_com_poiopro_orinative_MainActivity_gpuStatus(JNIEnv *env,jclass type) {
    char text[180];format_gpu(text,sizeof text);
    return (*env)->NewStringUTF(env,text);
}
#endif
JNIEXPORT jstring JNICALL Java_com_poiopro_orinative_MainActivity_boot(JNIEnv *env,jclass type,jbyteArray image,jbyteArray unity,jint assembly_fd,jint metadata_fd,jbyteArray settings,jobjectArray libraries) {
#ifdef LOAD_UNITY
    extern const unsigned char *settings_input;
    if(!libraries || (*env)->GetArrayLength(env,libraries)!=ENGINE_COUNT)
        return (*env)->NewStringUTF(env,"5|Unity resources|0|0");
    for(unsigned i=0;i<ENGINE_COUNT;i++){
        jbyteArray file=(*env)->GetObjectArrayElement(env,libraries,i);
        if(!file || (*env)->GetArrayLength(env,file)!=engine_files[i].size)
            return (*env)->NewStringUTF(env,"5|Unity resource size|0|0");
        (*env)->DeleteLocalRef(env,file);
    }
    if(!settings || (*env)->GetArrayLength(env,settings)!=SETTINGS_SIZE)
        return (*env)->NewStringUTF(env,"5|globalgamemanagers|0|0");
    if(!unity || (*env)->GetArrayLength(env,unity)!=UNITY_FILE_SIZE)
        return (*env)->NewStringUTF(env,"5|UnityPlayer.dll|0|0");
    jbyte *data=(*env)->GetByteArrayElements(env,unity,NULL);
    if(!data) return NULL;
    FILE *fp=fmemopen(data,UNITY_FILE_SIZE,"rb");
    int err=fp?map_module(fp,&gmod_unityplayer,UNITY_FILE_SIZE):73;
    if(fp) fclose(fp);
    (*env)->ReleaseByteArrayElements(env,unity,data,JNI_ABORT);
    if(err) return (*env)->NewStringUTF(env,"5|UnityPlayer mapping|0|0");
    int fd=dup(assembly_fd);
    fp=fd<0?NULL:fdopen(fd,"rb");
    err=fp?map_module(fp,&gmod_gameassembly,ASSEMBLY_FILE_SIZE):73;
    if(fp) fclose(fp);
    else if(fd>=0) close(fd);
    if(err) {
        munmap((void *)(uintptr_t)gmod_unityplayer.base,gmod_unityplayer.size);
        return (*env)->NewStringUTF(env,"5|GameAssembly mapping|0|0");
    }
    if(map_metadata(metadata_fd)) {
        release_modules();
        return (*env)->NewStringUTF(env,"5|Metadata mapping|0|0");
    }
#endif
    jsize n=(*env)->GetArrayLength(env,image);
    jbyte *p=(*env)->GetByteArrayElements(env,image,NULL);
#ifdef LOAD_UNITY
    jbyte *config=p?(*env)->GetByteArrayElements(env,settings,NULL):NULL;
    if(!config) {
        if(p) (*env)->ReleaseByteArrayElements(env,image,p,JNI_ABORT);
        munmap((void *)(uintptr_t)METADATA_BASE,METADATA_SIZE);
        release_modules();
        return NULL;
    }
    extern unsigned allow_guest_dx;
    allow_guest_dx=1;
    jbyteArray resources[ENGINE_COUNT]={0};
    unsigned used=0;
    while(used<ENGINE_COUNT) {
        jbyteArray file=(*env)->GetObjectArrayElement(env,libraries,used);
        if(!file) break;
        resources[used]=file;
        engine_inputs[used]=(const unsigned char*)(*env)->GetByteArrayElements(env,file,NULL);
        if(!engine_inputs[used]) break;
        used++;
    }
    if(used!=ENGINE_COUNT) {
        for(unsigned i=0;i<used;i++)
            (*env)->ReleaseByteArrayElements(env,resources[i],(jbyte*)engine_inputs[i],JNI_ABORT);
        (*env)->ReleaseByteArrayElements(env,settings,config,JNI_ABORT);
        (*env)->ReleaseByteArrayElements(env,image,p,JNI_ABORT);
        munmap((void *)(uintptr_t)METADATA_BASE,METADATA_SIZE);
        release_modules();
        return NULL;
    }
    settings_input=(const unsigned char *)config;
#else
    if(!p) return NULL;
#endif
    start((const unsigned char *)p,n);
#ifdef LOAD_UNITY
    record_unity();
    for(unsigned i=0;i<ENGINE_COUNT;i++){
        (*env)->ReleaseByteArrayElements(env,resources[i],(jbyte*)engine_inputs[i],JNI_ABORT);
        (*env)->DeleteLocalRef(env,resources[i]);
        engine_inputs[i]=NULL;
    }
    settings_input=NULL;
    (*env)->ReleaseByteArrayElements(env,settings,config,JNI_ABORT);
#endif
    (*env)->ReleaseByteArrayElements(env,image,p,JNI_ABORT);
    return (*env)->NewStringUTF(env,line);
}
#endif
