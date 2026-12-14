#pragma once
// Android UI is the only producer. The guest UI thread consumes Win32 messages.
// Keep key slots separate from the pointer so a drag can't starve a release.
typedef struct { unsigned vk,down,ms; } KeyStroke;
static KeyStroke strokes[128];
static unsigned key_in,key_out,held;
static unsigned char physical[256],key_down[256],key_pressed[256];
unsigned keys_consumed;
static const unsigned short scans[256]={
    [13]=0x1c,[16]=0x2a,[17]=0x1d,[27]=1,[32]=0x39,
    [37]=0x14b,[38]=0x148,[39]=0x14d,[40]=0x150,
    ['A']=0x1e,['B']=0x30,['C']=0x2e,['D']=0x20,['E']=0x12,['F']=0x21,
    ['G']=0x22,['H']=0x23,['I']=0x17,['J']=0x24,['K']=0x25,['L']=0x26,
    ['M']=0x32,['N']=0x31,['O']=0x18,['P']=0x19,['Q']=0x10,['R']=0x13,
    ['S']=0x1f,['T']=0x14,['U']=0x16,['V']=0x2f,['W']=0x11,['X']=0x2d,
    ['Y']=0x15,['Z']=0x2c,[9]=0x0f
};
void push_key(unsigned vk,unsigned down,unsigned ms){
    if(vk>=256 || !scans[vk] || down>1 || physical[vk]==down)return;
    unsigned index=__atomic_load_n(&key_in,__ATOMIC_RELAXED);
    unsigned used=index-__atomic_load_n(&key_out,__ATOMIC_ACQUIRE);
    // Each accepted press reserves one slot for its matching release.
    if(down && used+held+2>128)return;
    if(down)held++;else held--;
    physical[vk]=down;
    strokes[index%128]=(KeyStroke){vk,down,ms};
    __atomic_store_n(&key_in,index+1,__ATOMIC_RELEASE);
}
static int key_pending(void){
    return __atomic_load_n(&key_out,__ATOMIC_RELAXED)!=__atomic_load_n(&key_in,__ATOMIC_ACQUIRE);
}
static int input_match(CPU *c,unsigned msg){
    return (!A2 && !A3) || (msg>=(unsigned)A2 && msg<=(unsigned)A3);
}
static int next_input(CPU *c){
    if(active_worker || !A0)return 0;
    uint64_t h=guest_window;
    if(!h || (A1 && A1!=h) || !key_pending())return next_pointer(c);
    unsigned index=__atomic_load_n(&key_out,__ATOMIC_RELAXED);
    KeyStroke p=strokes[index%128];
    unsigned msg=p.down?0x100:0x101;
    if(!input_match(c,msg))return next_pointer(c);
    if(pointer_pending()){
        PointerEvent mouse=touches[__atomic_load_n(&touch_out,__ATOMIC_RELAXED)%64];
        if((int32_t)(p.ms-mouse.ms)>0 && next_pointer(c))return 1;
    }
    unsigned bits=1u|((unsigned)scans[p.vk]<<16)|(p.down?0:0xc0000000u);
    memset(PTR(A0),0,48);
    wr64(A0,h);wr32(A0+8,msg);wr64(A0+16,p.vk);wr64(A0+24,bits);
    wr32(A0+32,p.ms);wr32(A0+36,pointer_x);wr32(A0+40,pointer_y);
    if(AN(4)&1){
        key_down[p.vk]=p.down;
        if(p.down){
            key_pressed[p.vk]=1;
            __atomic_fetch_add(&keys_consumed,1,__ATOMIC_RELAXED);
        }
        last_input_ms=p.ms;
        __atomic_store_n(&key_out,index+1,__ATOMIC_RELEASE);
    }
    return 1;
}
static unsigned key_state(unsigned vk,int async){
    if(vk>=256)return 0;
    if(vk==1){
        unsigned v=(mouse_down?0x8000:0)|(async?mouse_pressed:0);
        if(async)mouse_pressed=0;
        return v;
    }
    unsigned v=(key_down[vk]?0x8000:0)|(async?key_pressed[vk]:0);
    if(async) key_pressed[vk]=0;
    return v;
}
USER(GetAsyncKeyState) { RET(key_state((unsigned)A0,1)); }
USER(GetKeyState) { RET(key_state((unsigned)A0,0)); }
USER(GetMessageTime) { RET(last_input_ms); }
USER(GetMessagePos) { RET((pointer_x&65535u)|((unsigned)pointer_y<<16)); }
USER(GetMessageExtraInfo) { RET(0); }
USER(GetKeyNameTextW){
    if(!A1 || (int)A2<=0){RET(0);return;}
    unsigned scan=(A0>>16)&511, vk=0;
    if(scan)for(unsigned n=0;n<256;n++)if(scans[n]==scan){vk=n;break;}
    char letter[2]={(char)vk,0};
    const char *name=vk>=65?letter:vk==13?"Enter":vk==16?"Shift":vk==17?"Ctrl":
        vk==27?"Esc":vk==32?"Space":vk==37?"Left":vk==38?"Up":vk==39?"Right":
        vk==40?"Down":vk==9?"Tab":"";
    unsigned i=0;
    while(name[i] && i+1<(unsigned)A2){wr16(A1+2*i,name[i]);i++;}
    wr16(A1+2*i,0);RET(i);
}
