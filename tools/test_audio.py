"""ARM64 guest WinMM to mocked AAudio, no songs, hardware playback or microphone."""
from boot import FLAGS,OUT,ROOT,SRC
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_X0,UC_ARM64_REG_LR,UC_ARM64_REG_PC,UC_ARM64_REG_SP
import lief,subprocess,sys
code=r"""
#include "cpu.h"
#define A0 c->rcx
#define A1 c->rdx
#define A2 c->r8
#define A3 c->r9
#define AN(n) rd64(c->rsp+8*(1+n))
#define RET(x) (c->rax=(x))
#define G(x) ((uint64_t)(uintptr_t)(x))
#define PTR(x) ((void*)(uintptr_t)(x))
#define EVENT_LIMIT 4
static struct {int live,signaled;} events[EVENT_LIMIT];
static unsigned last_msg;
static void fake_call(CPU *c,uint64_t fn){if(fn==123 && c->r8==77)last_msg=c->rdx;}
#define call_ind_slow fake_call
#include "android/audio_out.h"
#include "android/managed/android_sound.c"
static AAudioStream_dataCallback sink;
static int bad_format;
int AAudio_createStreamBuilder(AAudioStreamBuilder **p){*p=(void*)8;return 0;}
int AAudioStreamBuilder_delete(AAudioStreamBuilder *p){return 0;}
int AAudioStreamBuilder_openStream(AAudioStreamBuilder *p,AAudioStream **q){*q=(void*)12;return 0;}
int AAudioStream_close(AAudioStream *p){return 0;}
int AAudioStream_requestStart(AAudioStream *p){return 0;}
int AAudioStream_requestStop(AAudioStream *p){return 0;}
int AAudioStream_getFormat(AAudioStream *p){return bad_format?0:AAUDIO_FORMAT_PCM_I16;}
int AAudioStream_getChannelCount(AAudioStream *p){return 2;}
int AAudioStream_getSampleRate(AAudioStream *p){return 48000;}
void AAudioStreamBuilder_setSharingMode(AAudioStreamBuilder *b,int v){}
void AAudioStreamBuilder_setDirection(AAudioStreamBuilder *b,int v){}
void AAudioStreamBuilder_setUsage(AAudioStreamBuilder *b,int v){}
void AAudioStreamBuilder_setSampleRate(AAudioStreamBuilder *b,int v){}
void AAudioStreamBuilder_setChannelCount(AAudioStreamBuilder *b,int v){}
void AAudioStreamBuilder_setFormat(AAudioStreamBuilder *b,int v){}
void AAudioStreamBuilder_setDataCallback(AAudioStreamBuilder *b,AAudioStream_dataCallback cb,void *v){sink=cb;}
void AAudioStreamBuilder_setErrorCallback(AAudioStreamBuilder *b,AAudioStream_errorCallback cb,void *v){}
int pthread_mutex_lock(pthread_mutex_t *p){return 0;}
int pthread_mutex_unlock(pthread_mutex_t *p){return 0;}
int __android_log_print(int p,const char *tag,const char *fmt,...){return 0;}
static int16_t audio[2*1024];
static unsigned captured;
static int16_t *capture;
int usleep(unsigned us){
    if(us==10000){
        if(capture){
            if(captured>=96000)return 0;
            sink((AAudioStream*)12,NULL,capture+2*captured,480);
            captured+=480;
        }else sink((AAudioStream*)12,NULL,audio,240);
    }
    return 0;
}
#define API(n) Java_com_poiopro_orinative_MainActivity_##n
#define DO(n,a,b,d,e,res) do{A0=G(a);A1=G(b);A2=G(d);A3=G(e); I_winmm_dll_waveOut##n(c);if(c->rax!=(res))return __LINE__;}while(0)
#define REQUIRE(x) do{if(!(x))return __LINE__;}while(0)
static CPU cpu;
static uint64_t stack[128],header[6],handle;
static uint32_t position[3];
static uint16_t format[10]={1,2,48000,0,0xee00,2,4,16};
static int16_t impulse[8]={1600,-900,0,0,-300,0,0,0};
static float mono[441]={2,-2,0.25f};
__attribute__((retain)) int effect_test(void){
    uint32_t *params=(uint32_t*)0x4200000;
    unsigned n=params[0],ch=params[1],start=params[2],end=params[3];
    int16_t *input=(int16_t*)0x4210000;
    int16_t *output=(int16_t*)0x4300000;
    CPU *c=&cpu;
    c->stack_lo=G(stack);c->stack_hi=G(stack+128);c->rsp=G(stack+80);
    bad_format=0;
    API(soundSession)(NULL,NULL,1);
    API(soundFocus)(NULL,NULL,1);
    uint64_t baseline=atomic_load(&game_frames);
    stack[85]=stack[86]=0;
    format[0]=1;format[1]=ch;format[2]=44100;format[3]=0;
    wr32(G(format+4),44100*2*ch);
    format[6]=2*ch;format[7]=16;
    DO(Open,&handle,-1,format,0,0);
    unsigned done=0;
    for(unsigned j=0;j<n;){
        unsigned step=n-j>22050?22050:n-j;
        unsigned frames=(step*48000u+44099u)/44100u;
        header[0]=G(input+ch*j);header[1]=step*ch*2;header[3]=0;
        DO(PrepareHeader,handle,header,48,0,0);
        DO(Write,handle,header,48,0,0);
        for(unsigned k=0;k<frames;k+=192){
            sink((AAudioStream*)12,NULL,output+2*(done+k),frames-k<192?frames-k:192);
        }
        DO(UnprepareHeader,handle,header,48,0,0);
        done+=frames;j+=step;
    }
    REQUIRE(done==end-start && atomic_load(&game_frames)==baseline+done);
    DO(Close,handle,0,0,0,0);
    capture=(int16_t*)0x4400000;captured=0;
    REQUIRE(API(soundCheck)(NULL,NULL,start,end));
    REQUIRE(atomic_load(&game_frames)==baseline+done && captured>=done && captured<done+480);
    capture=NULL;
    API(soundSession)(NULL,NULL,0);
    return 0;
}
int main(){
    CPU *c=&cpu;
    c->stack_lo=G(stack);c->stack_hi=G(stack+128);c->rsp=G(stack+80);
    DO(GetNumDevs,0,0,0,0,0);
    API(soundSession)(NULL,NULL,1);
    API(soundFocus)(NULL,NULL,1);
    DO(GetNumDevs,0,0,0,0,1);
    stack[86]=1;
    DO(Open,0,-1,format,0,0);
    format[7]=8;
    DO(Open,0,-1,format,0,32);
    format[7]=16;
    stack[86]=0x50000;events[0].live=1;
    DO(Open,&handle,-1,format,1,0);
    REQUIRE(events[0].signaled && handle==SOUND_HANDLE);
    disconnected(device,NULL,AAUDIO_ERROR_DISCONNECTED);
    REQUIRE(atomic_load(&broken) && atomic_load(&reconnect));
    REQUIRE(host_sound_available() && playing && device && !atomic_load(&broken));
    events[0].signaled=0;
    header[0]=G(impulse);header[1]=sizeof impulse;
    DO(Write,handle,header,48,0,34);
    DO(PrepareHeader,handle,header,48,0,0);
    DO(Write,handle,header,48,0,0);
    DO(Write,handle,header,48,0,33);
    DO(Close,handle,0,0,0,33);
    sink((AAudioStream*)12,NULL,audio,2);
    REQUIRE(audio[0]==1600 && audio[1]==-900 && !audio[2]);
    position[0]=4;
    DO(GetPosition,handle,position,12,0,0);
    REQUIRE(position[1]==8 && !events[0].signaled);
    sink((AAudioStream*)12,NULL,audio,16);
    REQUIRE(audio[0]==-300 && !audio[4] && !audio[31]);
    DO(UnprepareHeader,handle,header,48,0,0);
    REQUIRE(events[0].signaled && header[3]==1);
    DO(Close,handle,0,0,0,0);
    format[0]=3;format[1]=1;format[2]=44100;format[7]=32;
    wr32(G(format+4),44100*4);
    stack[85]=77;stack[86]=0x30000;
    DO(Open,&handle,-1,format,123,0);
    REQUIRE(last_msg==0x3bb);
    header[0]=G(mono);header[1]=sizeof mono;
    DO(PrepareHeader,handle,header,48,0,0);
    DO(Write,handle,header,48,0,0);
    sink((AAudioStream*)12,NULL,audio,480);
    REQUIRE(audio[0]==32767 && audio[1]==32767 && audio[2]==audio[3] && audio[2]<0);
    position[0]=2;
    DO(GetPosition,handle,position,12,0,0);
    REQUIRE(last_msg==0x3bd && position[1]==441);
    DO(Write,handle,header,48,0,0);
    DO(Reset,handle,0,0,0,0);
    sink((AAudioStream*)12,NULL,audio,480);
    REQUIRE(!audio[0] && !audio[1] && header[3]==3);
    DO(Write,handle,header,48,0,0);
    API(soundFocus)(NULL,NULL,0);
    sink((AAudioStream*)12,NULL,audio,480);
    REQUIRE(!audio[0] && !audio[2] && atomic_load(&game_frames)==484);
    DO(Close,handle,0,0,0,0);
    REQUIRE(last_msg==0x3bc);
    API(soundFocus)(NULL,NULL,1);
    REQUIRE(API(soundCheck)(NULL,NULL,0,0) && atomic_load(&checks)==1 && atomic_load(&game_frames)==484);
    loaded_frames=241;
    preview[240][0]=-900;preview[240][1]=1440;
    REQUIRE(!API(soundCheck)(NULL,NULL,-1,2) && !API(soundCheck)(NULL,NULL,0,242));
    REQUIRE(API(soundCheck)(NULL,NULL,0,241) && atomic_load(&checks)==2);
    REQUIRE(audio[0]==-300 && audio[1]==480 && !audio[2] && !audio[3]);
    REQUIRE(atomic_load(&game_frames)==484 && !atomic_load(&request));
    API(soundFocus)(NULL,NULL,0);
    REQUIRE(!API(soundCheck)(NULL,NULL,0,241));
    API(soundFocus)(NULL,NULL,1);
    bad_format=1;
    REQUIRE(!API(soundCheck)(NULL,NULL,0,0));
    REQUIRE(API(soundFrames)(NULL,NULL)==-1);
    API(soundSession)(NULL,NULL,0);
    DO(GetNumDevs,0,0,0,0,0);
    return 0;
}
"""
exe=OUT/"boot/sound-fixture"
subprocess.run([*FLAGS,"-I",ROOT,"-static","-nostdlib","-Wl,--gc-sections,-e,main,--image-base=0x4000000",
    "-x","c","-",SRC/"offline.c","-o",exe],input=code,text=True,check=True)
elf=lief.parse(str(exe))
u=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
u.mem_map(0x4000000,0x200000)
stop=0x41ff000
for s in elf.segments:
    if s.type==lief.ELF.Segment.TYPE.LOAD:u.mem_write(s.virtual_address,bytes(s.content))
u.reg_write(UC_ARM64_REG_SP,stop-4096)
u.reg_write(UC_ARM64_REG_LR,stop)
u.emu_start(elf.entrypoint,stop,count=2000000)
assert u.reg_read(UC_ARM64_REG_PC)==stop
n=u.reg_read(UC_ARM64_REG_X0)
assert not n,(n,code.splitlines()[n-1])
print("ARM64 WinMM to mock AAudio: PCM16 stereo, float mono 44.1 to 48 kHz, callbacks, reset, underrun, mute, test click and separate effect preview passed")

if "--effects" in sys.argv:
    import array,struct,json
    import effect_inputs as fx
    path,_=fx.registered()[fx.NAME]
    fx.verified_preview()
    bank=fx.PREVIEW.read_bytes()
    meta=json.loads(fx.REPORT.read_text())["clips"]
    assert len(meta)==7 and meta[-1]["end"]*4==len(bank)
    u.mem_map(0x4200000,0x300000)
    u.mem_write(elf.get_symbol("preview").value,bank)
    u.mem_write(elf.get_symbol("loaded_frames").value,struct.pack("<I",len(bank)//4))
    for i,(c,samples,count) in enumerate(fx.decoded(path.read_bytes(),fx.inspect())):
        d=meta[i]
        assert d["name"]==c["name"] and d["source_frames"]==count
        u.mem_write(0x4200000,struct.pack("<IIII",count,c["channels"],d["start"],d["end"]))
        u.mem_write(0x4210000,samples.tobytes())
        u.reg_write(UC_ARM64_REG_SP,stop-4096)
        u.reg_write(UC_ARM64_REG_LR,stop)
        u.emu_start(elf.get_symbol("effect_test").value,stop,count=35000000)
        assert u.reg_read(UC_ARM64_REG_PC)==stop
        error=u.reg_read(UC_ARM64_REG_X0)
        assert not error,(error,code.splitlines()[error-1])
        expected=bank[4*d["start"]:4*d["end"]]
        # The last interpolated frame of each WinMM buffer holds its final
        # sample, since the next 500 ms buffer hasn't been submitted yet.
        streamed=bytearray(expected)
        ch=c["channels"]
        for k in range(22050,count,22050):
            a,b=samples[(k-1)*ch],samples[k*ch-1]
            struct.pack_into("<hh",streamed,(k//22050*24000-1)*4,a,b)
        assert u.mem_read(0x4300000,len(streamed))==streamed,c["name"]
        quiet=array.array("h",(x//3 if x>=0 else -((-x)//3) for x in array.array("h",expected)))
        assert u.mem_read(0x4400000,len(expected))==quiet.tobytes(),c["name"]
        print(c["name"],len(expected)//4,"frames: WinMM and isolated preview matched")
