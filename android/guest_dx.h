#pragma once
// Win64 function pointers are guest tokens. Never jump to a native vtable.
#include "scene.h"
#ifdef ORI_LOGIC_TRIAL
#include "managed/logic_trial.h"
#include "managed/stage_probe.h"
extern unsigned ori_track_io,ori_async_scene;
extern void ori_scene_copy(void *,const unsigned char *,unsigned,unsigned);
extern uint64_t ori_stage_start(void);
extern void ori_present_end(uint64_t);
extern void ori_read_end(uint64_t,uintptr_t,unsigned,unsigned);
#endif
#ifdef ORI_DUAL_TRIAL
#include "managed/dual.h"
static int dual_draw(CPU *,unsigned,unsigned,void *,const uint64_t *,unsigned *);
#endif
#ifdef ORI_SPLIT_TRIAL
#include "managed/split.h"
static int split_rendering(CPU *);
static void split_return(CPU *);
#endif
#define DX_D3D 0x7fe000020000ull
#define DX_GI 0x7fe000030000ull
#define DX_CALL_BASE 0x7fd000000000ull
static const struct {uint64_t module;const char *name;} dx_calls[]={
    {DX_D3D,"D3D11CreateDevice"},
    {DX_GI,"CreateDXGIFactory"},
    {DX_GI,"CreateDXGIFactory1"},
    {DX_GI,"CreateDXGIFactory2"}
};
static int dx_equal(uint64_t p,const char *s,int wide) {
    if(!p) return 0;
    for(;;p+=wide?2:1) {
        unsigned ch=wide?rd16(p):rd8(p);
        if(ch>='A' && ch<='Z') ch+=32;
        if(ch!=(unsigned char)*s++) return 0;
        if(!ch) return 1;
    }
}
static uint64_t dx_module(uint64_t p,int wide) {
    if(dx_equal(p,"d3d11.dll",wide)) return DX_D3D;
    if(dx_equal(p,"dxgi.dll",wide)) return DX_GI;
    return 0;
}

extern uint32_t native_dx(unsigned,unsigned,void*,const uint64_t*,void**) __attribute__((weak));
unsigned allow_guest_dx,dx_stats[8],dx_attempts,dx_requests[16][6];
typedef struct {uint64_t table; unsigned type,refs; void *object;} GuestObject;
// Shared modules may reference the same COM interface from several scenes.
// Index by native interface and wrapper type. Keep guest addresses stable.
enum { DX_CAP=65536, DX_BUCKETS=32768 };
static GuestObject guest_objects[DX_CAP];
static unsigned dx_chains[DX_CAP],dx_heads[DX_BUCKETS],dx_unused,dx_high,dx_live,dx_peak;
static unsigned dx_bucket(void *native,unsigned type){
    uint64_t h=G(native)>>3;
    h=(h^(h>>17)^type)*0x9e3779b97f4a7c15ull;
    return (unsigned)(h>>49);
}
static void dx_retire(CPU *c,GuestObject *obj){
    unsigned n=(unsigned)(obj-guest_objects)+1;
    unsigned *link=dx_heads+dx_bucket(obj->object,obj->type);
    while(*link && *link!=n) link=&dx_chains[*link-1];
    if(!*link) boot_stop(BAD_STATE,"COM index",c->fn,n);
    *link=dx_chains[n-1];
    obj->object=NULL;
    dx_chains[n-1]=dx_unused;
    dx_unused=n;
    dx_live--;
}
static uint64_t dx_tables[96][160];
#include "../build/dx-android/gen/dx_methods.inc"
extern void *guest_surface(unsigned,unsigned) __attribute__((weak));
unsigned graphics_presents;
static uint64_t guest_window;
unsigned graphics_calls,graphics_objects,graphics_level,graphics_shaders,graphics_failed,graphics_draws;
uint32_t graphics_recent[16];
static GuestObject *dx_find(uint64_t p) {
    uint64_t offset=p-G(guest_objects);
    if(offset<sizeof guest_objects && !(offset%sizeof(GuestObject))) {
        GuestObject *obj=guest_objects+offset/sizeof(GuestObject);
        if(obj->object) return obj;
    }
    return NULL;
}
static void dx_wrap(CPU *c,uint64_t dst,unsigned type,void *native){
    if(!dst || !native) boot_stop(BAD_STATE,"invalid COM result",c->fn,type);
    if(type>=96) boot_stop(BAD_STATE,"COM type",c->fn,type);
    unsigned b=dx_bucket(native,type);
    for(unsigned n=dx_heads[b];n;n=dx_chains[n-1]){
        GuestObject *o=guest_objects+n-1;
        if(o->object==native && o->type==type){
            o->refs++;wr64(dst,G(o));return;
        }
    }
    unsigned i;
    if(dx_unused){i=dx_unused-1;dx_unused=dx_chains[i];}
    else if(dx_high<DX_CAP)i=dx_high++;
    else boot_stop(BAD_STATE,"COM handle capacity",c->fn,type);
    graphics_objects++;
    if(++dx_live>dx_peak)dx_peak=dx_live;
    if(!dx_tables[type][0])for(unsigned j=0;j<160;j++)dx_tables[type][j]=DX_CALL_BASE+0x1000*type+16*j;
    guest_objects[i]=(GuestObject){G(dx_tables[type]),type,1,native};
    dx_chains[i]=dx_heads[b];dx_heads[b]=i+1;
    wr64(dst,G(&guest_objects[i]));
}
static void guest_graphics(CPU *c,uint64_t addr) {
#ifdef ORI_LOGIC_TRIAL
    if(__builtin_expect(ori_logic_active&48u,0))ori_prep_forget();
#endif
#ifdef ORI_DUAL_TRIAL
    if(__builtin_expect(dual_mode==2,0))dual_fence();
#endif
    unsigned kind=(addr-DX_CALL_BASE)>>12,slot=(addr>>4)&255;
#ifdef ORI_SPLIT_TRIAL
    // Never look up a guest resource on a different worker, or let any COM
    // lifetime operation, map, query or Present pass outstanding commands.
    int capture=0;
    if(__builtin_expect(split_mode==2,0)){
        capture=split_rendering(c) && split_supported(kind,slot);
        if(!capture)split_drain();
    }
#endif
    if((addr&15) || kind>=96 || (!kind && slot>=4))
        boot_stop(BAD_CALL,"unknown graphics token",c->fn,addr);
    if(!allow_guest_dx || !native_dx)
        boot_stop(BAD_STATE,kind?"unbound COM":dx_calls[slot].name,c->fn,kind?slot:A0);
    graphics_recent[graphics_calls++%16]=kind*256+slot;
    uint64_t a[16]={A0,A1,A2,A3};
    void *out=NULL;
    if(!kind && slot) {
        uint64_t dst=a[slot==3?2:1];
        if(!dst || !a[slot==3?1:0]) {RET(0x80070057);return;}
        wr64(dst,0);
        unsigned hr=native_dx(0,slot,NULL,a,&out);
        if(!hr) dx_wrap(c,dst,1,out);
        RET(hr);return;
    }
    GuestObject *obj=dx_find(A0);
    if(!kind) {
        if(A0 && (!obj || obj->type!=2)) boot_stop(BAD_STATE,"DX adapter",c->fn,A0);
        for(unsigned i=4;i<10;i++) a[i]=AN(i);
        if(A2 || (unsigned)a[5]>16 || ((unsigned)a[5] && !a[4]))
            boot_stop(BAD_STATE,"D3D11 arguments",c->fn,A2);
        dx_stats[4]=(unsigned)a[5]?rd32(a[4]):0;
        dx_stats[5]=A3; dx_stats[6]=A1;
        void *created[2]={NULL,NULL};
        uint64_t level_dst=a[8];
        a[8]=G(&graphics_level);
        unsigned hr=native_dx(0,0,obj?obj->object:NULL,a,created);
        if(level_dst && !hr) wr32(level_dst,graphics_level);
        dx_stats[7]=hr;
        if(dx_attempts<16) {
            unsigned *call=dx_requests[dx_attempts++];
            call[0]=hr; call[1]=(unsigned)a[5];
            for(unsigned i=0;i<4 && i<call[1];i++) call[2+i]=rd32(a[4]+4*i);
        }
        // The renderer needs a real device and immediate context. Returning
        // a null device on the failure path leads to a dereference in Unity.
        if(hr&0x80000000u) {
            boot_stop(BAD_STATE,"D3D11CreateDevice HRESULT",c->fn,hr);
        }
        for(unsigned i=0;i<2;i++) {
            uint64_t dst=a[i?9:7];
            if(dst) dx_wrap(c,dst,4+i,created[i]);
            else native_dx(4+i,2,created[i],NULL,NULL);
        }
        RET(hr);return;
    }
    if(!obj || obj->type!=kind) boot_stop(BAD_STATE,"invalid COM interface",c->fn,addr);
    if(!slot || (slot==6 && (kind<=3 || (kind>=8 && kind<=13)))) {
        if(!A1 || !A2) {RET(0x80004003);return;}
        void *query[2]={NULL,NULL};
        wr64(A2,0);
        unsigned hr=native_dx(kind,slot,obj->object,a,query);
        if(!hr) dx_wrap(c,A2,(unsigned)G(query[1]),query[0]);
        RET(hr);return;
    }
    if(kind==1 && slot==10) {
        GuestObject *dev=dx_find(A1);
        if(!dev || !A2 || !A3) {RET(0x80070057u);return;}
        wr64(A3,0);
        uint64_t window=rd64(A2+48);
        if(window-0x4200>=16) boot_stop(BAD_STATE,"swapchain HWND",c->fn,window);
        a[1]=G(dev->object);
        a[4]=guest_surface?G(guest_surface(rd32(A2),rd32(A2+4))):0;
        if(!a[4]) boot_stop(BAD_STATE,"Android surface unavailable",c->fn,window);
        unsigned hr=native_dx(kind,slot,obj->object,a,&out);
        if(!hr) {
            guest_window=window;
            dx_wrap(c,A3,10,out);
        }
        RET(hr);return;
    }
    if((kind==10 || kind==13) && (slot==7 || slot==9 || slot==15)) {
        uint64_t dst=slot==7?A2:slot==9?A3:A1;
        if(!dst) {RET(0x80070057u);return;}
        wr64(dst,0);
        void *query[2]={NULL,(void*)3};
        unsigned hr=native_dx(kind,slot,obj->object,a,query);
        if(!hr) dx_wrap(c,dst,(unsigned)G(query[1]),query[0]);
        RET(hr);return;
    }
    if(kind==10 || kind==13){
        if(slot==12) a[2]=guest_window;
        if(slot==13) {a[4]=AN(4);a[5]=AN(5);}
    }
    if(kind==3 && slot==8) a[4]=AN(4);
    if(kind==3 && slot==9 && A3) {
        GuestObject *dev=dx_find(A3);
        if(!dev) {RET(0x80070057u);return;}
        a[3]=G(dev->object);
    }
    if(kind==1 && slot==8) {
        // Android owns focus and mode switches. Associate only a guest window.
        if(A1 && (A1-0x4200>=16)) {RET(0x887a0001);return;}
        RET(0);return;
    }
    if(slot>=160) boot_stop(BAD_STATE,"COM slot",c->fn,slot);
    const DxMethod *m=&dx_method[kind][slot];
    if(m->name) {
        uint64_t array[128],dst=0;
        for(unsigned i=4;i<=m->argc;i++) a[i]=AN(i);
        // The generated masks contain only argument positions in this signature.
        // Scalar calls such as Draw need no XMM or COM translation.
        if(m->xmm) {
            for(unsigned i=1;i<4;i++) if(m->xmm&(1u<<i)) a[i]=c->xmm[i].u[0];
        }
        for(unsigned mask=m->inputs;mask;mask&=mask-1) {
            unsigned i=__builtin_ctz(mask);
            if(!a[i]) continue;
            GuestObject *arg=dx_find(a[i]);
            if(!arg) boot_stop(BAD_STATE,"COM parameter",c->fn,kind*256+slot);
            a[i]=G(arg->object);
        }
        if(m->arr && a[m->arr]) {
            unsigned count=a[m->count];
            if(count>128) boot_stop(BAD_STATE,"COM array size",c->fn,count);
            for(unsigned i=0;i<count;i++){
                uint64_t ref=rd64(a[m->arr]+8*i);
                GuestObject *arg=dx_find(ref);
                if(ref && !arg) boot_stop(BAD_STATE,"COM array element",c->fn,i);
                array[i]=arg?G(arg->object):0;
            }
            a[m->arr]=G(array);
        }
        if(m->output && (dst=a[m->output])) {wr64(dst,0);a[m->output]=G(&out);}
        unsigned hr;
#ifdef ORI_SPLIT_TRIAL
        if(capture){
            int accepted=split_record(kind,slot,obj->object,a,native_dx,1);
            if(accepted){
                if(slot==12 || slot==13 || slot==20 || slot==21 || slot==38)graphics_draws++;
                RET(0);
                // All transient arguments are owned by the page now. Don't
                // dereference the wrapper or stack arguments after resuming.
                if(accepted==2)split_return(c);
                return;
            }
            split_drain();
        }
#endif
#ifdef ORI_DUAL_TRIAL
        if(!(__builtin_expect(dual_mode!=0,0) && dual_scalar(kind,slot) &&
             !m->arr && !m->inputs && !m->output && !m->xmm &&
             dual_draw(c,kind,slot,obj->object,a,&hr)))
#endif
        {
#ifdef ORI_LOGIC_TRIAL
            unsigned op=ST_COUNT;
            if(__builtin_expect(ori_stage_enabled,0)){
                op=stage_operation(kind,slot,0);
                if(op==ST_OTHER){
                    GuestObject *input=dx_find(A1);
                    if(input)op=stage_operation(kind,slot,input->type);
                }
            }
            uint64_t start=op<ST_COUNT?ori_stage_start():0;
#endif
            hr=native_dx(kind,slot,obj->object,a,NULL);
#ifdef ORI_LOGIC_TRIAL
            if(op<ST_COUNT)ori_stage_call(op,start,A1,(unsigned)A2,hr);
#endif
        }
#ifdef ORI_LOGIC_TRIAL
        // A1 is still the guest resource token, whereas a[1] has been
        // translated for native_dx. Never examine an unsuccessful Map.
        if(__builtin_expect(slot==14 && (kind==5 || kind==7) && (ori_logic_active&48u),0)
           && !hr && a[5]){
            GuestObject *resource=dx_find(A1);
            if(resource && resource->type==20)
                ori_prep_offer(resource->type,a[2],a[3],a[4],rd64(a[5]),rd32(a[5]+8),rd32(a[5]+12));
        }
#endif
        if((kind==4 || kind==6) && slot>=12 && slot<=18){
            if(hr&0x80000000u) graphics_failed++;
            else if(out) graphics_shaders++;
        }
        if((kind==5 || kind==7) && (slot==12 || slot==13 || slot==20 || slot==21 || slot==38 || slot==39 || slot==40))
            graphics_draws++;
        if(dst && out) dx_wrap(c,dst,m->result,out);
        RET(hr);return;
    }
    unsigned wrapped=kind==1 && (slot==7 || slot==12)?2:kind==2 && slot==7?3:0;
    if(wrapped && !A2) {RET(0x80070057);return;}
    if(wrapped) wr64(A2,0);
#ifdef ORI_LOGIC_TRIAL
    extern int ori_loading_probe(unsigned,unsigned,unsigned);
    if((kind==10 || kind==13) && slot==8 &&
       ori_loading_probe(graphics_presents,(unsigned)a[1],(unsigned)a[2])){
        // The pinned DXVK path checks the swap chain and device on TEST.
        // Forward its HRESULT and never register a display or a PixelCopy.
        a[2]=1; // DXGI_PRESENT_TEST
        unsigned result=native_dx(kind,slot,obj->object,a,&out);
        RET(result);return;
    }
    int track=ori_track_io && (kind==10 || kind==13) && slot==8 && !(A2&1);
    uint64_t begin=track?ori_stage_start():0;
#endif
    unsigned hr=native_dx(kind,slot,obj->object,a,&out);
#ifdef ORI_LOGIC_TRIAL
    if(track)ori_present_end(begin);
#endif
    if(hr==0x80004001u) boot_stop(BAD_STATE,"DXGI method",c->fn,kind*256+slot);
    if((kind==10 || kind==13) && slot==8 && !hr && !(A2&1)) {
        extern const unsigned char *scene_inputs[];
        graphics_presents++;
        extern void inspect_frame(unsigned) __attribute__((weak));
        if(inspect_frame) inspect_frame(graphics_presents);
        // Keep collecting real frames after a scene lookup so the diagnostic
        // distinguishes a transient loading screen from a missing level.
        static unsigned absent_since;
        uint64_t missing[SCENE_WORDS]={0};
        static uint64_t previous_missing[SCENE_WORDS];
        for(unsigned i=STARTUP_LEVEL;i<SCENE_COUNT;i++){
            unsigned word=i/SCENE_WORD_BITS;
            if(i!=EFFECT_STREAM && !scene_inputs[i])
                missing[word]|=scene_queries[word] & scene_bit(i);
        }
        unsigned first=SCENE_WORDS;
        for(unsigned w=0;w<SCENE_WORDS;w++){
            if(missing[w]!=previous_missing[w])absent_since=0;
            previous_missing[w]=missing[w];
            if(missing[w] && first==SCENE_WORDS)first=w;
        }
        if(first!=SCENE_WORDS){
            if(!absent_since)absent_since=graphics_presents;
            if(graphics_presents-absent_since>=120)
                boot_stop(BAD_STATE,"scene data unavailable",c->fn,scene_queries[first]);
        }
        if(graphics_presents>=120 && !graphics_draws && (scene_queries[0]&1) && !scene_inputs[0])
            boot_stop(BAD_STATE,"level0 unavailable",c->fn,scene_queries[0]);
    }
    if(slot==1) obj->refs++;
    if(slot==2 && !--obj->refs) dx_retire(c,obj);
    if(wrapped && !hr) dx_wrap(c,A2,wrapped,out);
    RET(hr);
}

void release_graphics(void) {
#ifdef ORI_SPLIT_TRIAL
    split_stop();
#endif
#ifdef ORI_DUAL_TRIAL
    dual_stop();
#endif
    if(!native_dx) return;
    for(unsigned i=dx_high;i>0;i--) {
        GuestObject *obj=guest_objects+i-1;
        if(!obj->object) continue;
        while(obj->refs) {
            native_dx(obj->type,2,obj->object,NULL,NULL);
            obj->refs--;
        }
        obj->object=NULL;
    }
    memset(dx_heads,0,sizeof dx_heads);
    dx_unused=dx_high=dx_live=0;
}
