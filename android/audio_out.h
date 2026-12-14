#pragma once
// Single producer on the guest OS thread. Only samples and counters cross
// the Android callback boundary. All WAVEHDR access stays on the guest thread.
enum { SOUND_RING=65536, SOUND_RATE=48000, SOUND_HANDLE=0x6d00, HEADER_LIMIT=64 };
typedef struct {uint64_t header,finish;} SoundBlock;
static int16_t samples[SOUND_RING][2];
static uint64_t sound_write,sound_read,sound_drop;
static struct {
    unsigned rate,channels,step,bits,notify,first,count;
    uint64_t callback,user,base,frames;
    SoundBlock pending[HEADER_LIMIT];
} wave;
static unsigned sound_notifying;
extern int host_sound_start(void) __attribute__((weak));
extern int host_sound_available(void) __attribute__((weak));
extern void host_sound_idle(void) __attribute__((weak));
static uint64_t sound_load(uint64_t *value){return __atomic_load_n(value,__ATOMIC_ACQUIRE);}
static void sound_store(uint64_t *value,uint64_t n){__atomic_store_n(value,n,__ATOMIC_RELEASE);}
unsigned pull_sound(int16_t *out,unsigned frames){
    uint64_t pos=sound_load(&sound_read),skip=sound_load(&sound_drop);
    if(pos<skip)pos=skip;
    uint64_t available=sound_load(&sound_write)-pos;
    unsigned take=available<frames?(unsigned)available:frames;
    for(unsigned i=0;i<take;i++){
        unsigned index=(pos+i)&(SOUND_RING-1);
        out[i*2]=samples[index][0];out[i*2+1]=samples[index][1];
    }
    if(frames>take)memset(out+2*take,0,(frames-take)*4);
    sound_store(&sound_read,pos+take);
    return take;
}
static int sound_present(void){return host_sound_available && host_sound_available();}
static void sound_notify(CPU *c,unsigned msg,uint64_t p){
    if(wave.notify==0x50000){
        uint64_t h=wave.callback;
        if(h-1<EVENT_LIMIT && events[h-1].live)events[h-1].signaled=1;
    }else if(wave.notify==0x30000 && wave.callback && c->rsp>=c->stack_lo+128 && c->rsp<=c->stack_hi){
        CPU before=*c;
        c->rsp=(c->rsp-64)&~15ull;
        c->rcx=SOUND_HANDLE;c->rdx=msg;c->r8=wave.user;c->r9=p;
        wr64(c->rsp+32,0);
        PUSH(c,0);
        sound_notifying++;
        call_ind_slow(c,wave.callback);
        sound_notifying--;
        *c=before;
    }
}
static void sound_pump(CPU *c,int reset){
    if(!wave.count || sound_notifying)return;
    uint64_t consumed=sound_load(&sound_read);
    if(!reset && !sound_present()){
        sound_store(&sound_drop,sound_load(&sound_write));
        reset=1;
    }
    unsigned remaining=wave.count;
    while(wave.count && remaining--){
        SoundBlock block=wave.pending[wave.first];
        if(!reset && block.finish>consumed)break;
        wave.first=(wave.first+1)%HEADER_LIMIT;wave.count--;
        wr32(block.header+24,(rd32(block.header+24)&~16u)|1u);
        sound_notify(c,0x3bd,block.header);
    }
}
#define WAVE(fn) void I_winmm_dll_waveOut##fn(CPU *c)
#define CHECK_DEVICE() do {if(!wave.rate || A0!=SOUND_HANDLE){RET(5);return;}sound_pump(c,0);}while(0)
void I_winmm_dll_waveInGetNumDevs(CPU *c){RET(0);}
WAVE(GetNumDevs){RET(sound_present());}
static void sound_caps(CPU *c,unsigned wide){
    if(!sound_present() || (A0 && A0!=SOUND_HANDLE && (unsigned)A0!=0xffffffffu)){RET(2);return;}
    if(!A1 || !A2){RET(11);return;}
    unsigned char cap[84]={0};
    const char name[]="Android PCM";
    uint64_t p=G(cap);
    wr32(p+4,0x00010000);
    for(unsigned i=0;i<sizeof name;i++)cap[8+(wide?2:1)*i]=name[i];
    unsigned off=wide?72:40;
    wr32(p+off,0xccc0);wr16(p+off+4,2);
    unsigned n=(unsigned)A2;
    memcpy(PTR(A1),cap,n<off+12?n:off+12);
    RET(0);
}
WAVE(GetDevCapsA){sound_caps(c,0);}
WAVE(GetDevCapsW){sound_caps(c,1);}
WAVE(Open){
    unsigned flags=(unsigned)AN(5),notify=flags&0x70000;
    if(!sound_present() || ((unsigned)A1 && (unsigned)A1!=0xffffffffu)){RET(2);return;}
    if(!A2 || (!A0 && !(flags&1))){RET(11);return;}
    unsigned tag=rd16(A2),ch=rd16(A2+2),hz=rd32(A2+4),step=rd16(A2+12),bits=rd16(A2+14);
    if((ch!=1 && ch!=2) || (hz!=48000 && hz!=44100 && hz!=22050) ||
       !((tag==1 && bits==16) || (tag==3 && bits==32)) || step!=ch*(bits/8) ||
       rd32(A2+8)!=hz*step){RET(32);return;}
    if(flags&1){RET(0);return;}
    if(wave.rate){RET(4);return;}
    if((notify && notify!=0x50000 && notify!=0x30000) || (notify && !A3) ||
       (notify==0x50000 && (A3-1>=EVENT_LIMIT || !events[A3-1].live))){RET(10);return;}
    if(!host_sound_start || !host_sound_start()){RET(6);return;}
    wave.rate=hz;wave.channels=ch;wave.bits=bits;wave.step=step;wave.notify=notify;
    wave.callback=A3;wave.user=AN(4);wave.base=sound_load(&sound_write);
    wr64(A0,SOUND_HANDLE);sound_notify(c,0x3bb,0);RET(0);
}
WAVE(PrepareHeader){
    CHECK_DEVICE();
    if(!A1 || A2<48 || !rd64(A1) || !rd32(A1+8)){RET(11);return;}
    wr32(A1+24,rd32(A1+24)|2u);RET(0);
}
WAVE(UnprepareHeader){
    CHECK_DEVICE();
    if(!A1 || A2<48){RET(11);return;}
    unsigned flags=rd32(A1+24);
    if(flags&16){RET(33);return;}
    wr32(A1+24,flags&~2u);RET(0);
}
static int16_t sample_at(uint64_t p){
    if(wave.bits==16)return (int16_t)rd16(p);
    float v=rdf(p);
    if(v!=v)return 0;
    return v>=1?32767:v<=-1?-32768:(int16_t)(32767*v);
}
WAVE(Write){
    CHECK_DEVICE();
    if(!A1 || A2<48 || !rd64(A1) || !rd32(A1+8) || rd32(A1+8)%wave.step){RET(11);return;}
    unsigned flags=rd32(A1+24);
    if(!(flags&2)){RET(34);return;}
    if((flags&16) || wave.count==HEADER_LIMIT){RET(33);return;}
    if(flags&12){RET(8);return;}
    uint64_t src=rd64(A1),n=rd32(A1+8)/wave.step;
    uint64_t w=sound_load(&sound_write),r=sound_load(&sound_read);
    uint64_t end=wave.base+((wave.frames+n)*SOUND_RATE+wave.rate-1)/wave.rate;
    if(end-r>SOUND_RING){RET(33);return;}
    if(!sound_present()){RET(6);return;}
    for(uint64_t i=w;i<end;i++){
        uint64_t at=(i-wave.base)*wave.rate;
        unsigned f=at%SOUND_RATE;
        uint64_t index=at/SOUND_RATE-wave.frames;
        unsigned slot=i&(SOUND_RING-1);
        for(unsigned k=0;k<wave.channels;k++){
            uint64_t p=src+index*wave.step+k*(wave.bits/8);
            int a=sample_at(p),b=(f && index+1<n)?sample_at(p+wave.step):a;
            samples[slot][k]=(int16_t)(a+((int64_t)(b-a)*f)/SOUND_RATE);
        }
        if(wave.channels==1)samples[slot][1]=samples[slot][0];
    }
    wr32(A1+24,(flags|16u)&~1u);
    wave.pending[(wave.first+wave.count)%HEADER_LIMIT]=(SoundBlock){A1,end};
    wave.count++;wave.frames+=n;
    sound_store(&sound_write,end);RET(0);
}
WAVE(GetPosition){
    CHECK_DEVICE();
    if(!A1 || A2<12){RET(11);return;}
    uint64_t pos=sound_load(&sound_read);
    uint64_t played=pos>wave.base?(pos-wave.base)*wave.rate/SOUND_RATE:0;
    if(played>wave.frames)played=wave.frames;
    unsigned kind=rd32(A1);
    if(kind==4)played*=wave.step;
    else if(kind!=2){wr32(A1,1);played=1000*played/wave.rate;}
    wr32(A1+4,played);RET(0);
}
WAVE(Reset){
    CHECK_DEVICE();
    wave.base=sound_load(&sound_write);wave.frames=0;
    sound_store(&sound_drop,wave.base);
    sound_pump(c,1);RET(0);
}
WAVE(Close){
    CHECK_DEVICE();
    if(wave.count || sound_notifying){RET(33);return;}
    sound_notify(c,0x3bc,0);
    memset(&wave,0,sizeof wave);
    if(host_sound_idle)host_sound_idle();
    RET(0);
}
#undef WAVE
#undef CHECK_DEVICE
