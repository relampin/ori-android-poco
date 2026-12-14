#include <jni.h>
#include <aaudio/AAudio.h>
#include <android/log.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <string.h>
#include <unistd.h>

// The driver thread never touches a guest pointer, waits on a lock, or calls Java.
extern unsigned pull_sound(int16_t *,unsigned);
static pthread_mutex_t lock=PTHREAD_MUTEX_INITIALIZER;
static AAudioStream *device;
static _Atomic int active,foreground,broken,reconnect;
// Preview data is validated by the Activity and written once before playback.
enum { MAX_PREVIEW=262144 };
static int16_t preview[MAX_PREVIEW][2];
static unsigned loaded_frames;
static _Atomic unsigned checks;
static _Atomic uint64_t request; // upper word is frame cursor + 1 (0 for click), lower word is frames left
static _Atomic uint64_t game_frames;
static int playing;
static aaudio_data_callback_result_t render(AAudioStream *s,void *arg,void *buffer,int32_t frames){
    int16_t *out=buffer;
    if(frames<=0)return AAUDIO_CALLBACK_RESULT_CONTINUE;
    unsigned count=pull_sound(out,(unsigned)frames);
    if(!atomic_load(&foreground) || !atomic_load(&active)){
        memset(out,0,4u*frames);
        return AAUDIO_CALLBACK_RESULT_CONTINUE;
    }
    if(count)atomic_fetch_add(&game_frames,count);
    // Only a user tap can queue a preview. This path never increments game_frames.
    uint64_t before=atomic_load(&request);
    unsigned left=(unsigned)before, cursor=before>>32;
    if(left){
        for(int i=0;i<frames && left;i++,left--){
            int click=0;
            if(!cursor){
                uint32_t noise=left*0x9e3779b9u;
                noise^=noise>>16;noise*=0x7feb352du;noise^=noise>>15;
                click=((int)(noise&8191)-4096)*(int)left/960;
            }
            for(unsigned ch=0;ch<2;ch++){
                int extra=cursor?preview[cursor-1][ch]/3:click;
                int v=out[2*i+ch]+extra;
                out[2*i+ch]=v>32767?32767:v<-32768?-32768:v;
            }
            if(cursor)cursor++;
        }
        uint64_t next=left?((uint64_t)cursor<<32)|left:0;
        if(atomic_compare_exchange_strong(&request,&before,next) && !left)atomic_fetch_add(&checks,1);
    }
    return AAUDIO_CALLBACK_RESULT_CONTINUE;
}
static void disconnected(AAudioStream *s,void *arg,aaudio_result_t code){
    atomic_store(&broken,1);
    atomic_store(&reconnect,1);
}
static void shutdown_stream(void){
    if(!device)return;
    AAudioStream_requestStop(device);
    AAudioStream_close(device);
    device=NULL;
}
static int start_locked(void){
    if(!atomic_load(&active))return 0;
    if(device && !atomic_load(&broken))return 1;
    shutdown_stream();
    atomic_store(&broken,0);
    atomic_store(&reconnect,0);
    AAudioStreamBuilder *b=NULL;
    aaudio_result_t code=AAudio_createStreamBuilder(&b);
    if(code==AAUDIO_OK){
        AAudioStreamBuilder_setDirection(b,AAUDIO_DIRECTION_OUTPUT);
        AAudioStreamBuilder_setSharingMode(b,AAUDIO_SHARING_MODE_SHARED);
        AAudioStreamBuilder_setFormat(b,AAUDIO_FORMAT_PCM_I16);
        AAudioStreamBuilder_setChannelCount(b,2);
        AAudioStreamBuilder_setSampleRate(b,48000);
        AAudioStreamBuilder_setUsage(b,AAUDIO_USAGE_GAME);
        AAudioStreamBuilder_setDataCallback(b,render,NULL);
        AAudioStreamBuilder_setErrorCallback(b,disconnected,NULL);
        code=AAudioStreamBuilder_openStream(b,&device);
        AAudioStreamBuilder_delete(b);
        if(code==AAUDIO_OK){
            if(AAudioStream_getFormat(device)!=AAUDIO_FORMAT_PCM_I16 ||
               AAudioStream_getSampleRate(device)!=48000 || AAudioStream_getChannelCount(device)!=2)
                code=AAUDIO_ERROR_INVALID_FORMAT;
            else code=AAudioStream_requestStart(device);
        }
    }
    __android_log_print(ANDROID_LOG_INFO,"OriAudio","Open result=%d rate=48000 channels=2",code);
    if(code!=AAUDIO_OK){shutdown_stream();atomic_store(&broken,1);return 0;}
    return 1;
}
int host_sound_available(void){
    if(!atomic_load(&active))return 0;
    // Reopen on the guest thread, never inside an AAudio error/data callback.
    if(atomic_load(&broken) && atomic_exchange(&reconnect,0)){
        pthread_mutex_lock(&lock);
        if(atomic_load(&broken) && atomic_load(&active)){
            if(playing)playing=start_locked();
            else {shutdown_stream();atomic_store(&broken,0);}
        }
        pthread_mutex_unlock(&lock);
    }
    return atomic_load(&active) && !atomic_load(&broken);
}
int host_sound_start(void){
    pthread_mutex_lock(&lock);
    playing=start_locked();
    pthread_mutex_unlock(&lock);
    return playing;
}
void host_sound_idle(void){
    pthread_mutex_lock(&lock);
    playing=0;
    if(!atomic_load(&request))shutdown_stream();
    pthread_mutex_unlock(&lock);
}
JNIEXPORT void JNICALL Java_com_poiopro_orinative_MainActivity_soundFocus(JNIEnv *env,jclass cls,jboolean enabled){
    atomic_store(&foreground,!!enabled);
    if(!enabled)atomic_store(&request,0);
}
JNIEXPORT void JNICALL Java_com_poiopro_orinative_MainActivity_soundSession(JNIEnv *env,jclass cls,jboolean enable){
    pthread_mutex_lock(&lock);
    if(enable && !atomic_load(&active)){
        atomic_store(&broken,0);
        atomic_store(&reconnect,0);
    }
    atomic_store(&active,!!enable);
    if(!enable){
        shutdown_stream();
        playing=0;
        atomic_store(&request,0);
    }
    pthread_mutex_unlock(&lock);
}
JNIEXPORT jlong JNICALL Java_com_poiopro_orinative_MainActivity_soundFrames(JNIEnv *env,jclass cls){
    return atomic_load(&broken)?-1:(jlong)atomic_load(&game_frames);
}
JNIEXPORT jboolean JNICALL Java_com_poiopro_orinative_MainActivity_loadEffects(JNIEnv *env,jclass cls,jbyteArray pcm){
    if(!pcm)return 0;
    jsize n=(*env)->GetArrayLength(env,pcm);
    if(n<=0 || (n&3) || n>sizeof preview)return 0;
    pthread_mutex_lock(&lock);
    int ok=0;
    if(!loaded_frames && !atomic_load(&active) && !device){
        (*env)->GetByteArrayRegion(env,pcm,0,n,(jbyte*)preview);
        if(!(*env)->ExceptionCheck(env)){loaded_frames=n/4;ok=1;}
    }
    pthread_mutex_unlock(&lock);
    return ok;
}
JNIEXPORT jboolean JNICALL Java_com_poiopro_orinative_MainActivity_soundCheck(JNIEnv *env,jclass cls,jint start,jint end){
    pthread_mutex_lock(&lock);
    unsigned before=atomic_load(&checks);
    int click=start==0 && end==0;
    int valid=click || (start>=0 && start<end && (unsigned)end<=loaded_frames && end-start<=96000);
    if(!valid || atomic_load(&request) || !atomic_load(&foreground) || !start_locked()){
        if(!playing && atomic_load(&broken))atomic_store(&reconnect,1);
        pthread_mutex_unlock(&lock);
        return 0;
    }
    uint64_t ticket=click?960:((uint64_t)(start+1)<<32)|(unsigned)(end-start);
    atomic_store(&request,ticket);
    pthread_mutex_unlock(&lock);
    // Waiting for a manual test must never block WinMM open/close.
    int ok=0;
    for(int i=0;i<300 && atomic_load(&active) && !atomic_load(&broken) && atomic_load(&foreground);i++){
        if(atomic_load(&checks)!=before){ok=1;break;}
        usleep(10000);
    }
    if(ok)usleep(150000);
    pthread_mutex_lock(&lock);
    atomic_store(&request,0);
    if(!playing)shutdown_stream();
    pthread_mutex_unlock(&lock);
    __android_log_print(ANDROID_LOG_INFO,"OriAudio","Diagnostic %s start=%d end=%d delivered=%d",click?"click":"effect",start,end,ok);
    return ok;
}
