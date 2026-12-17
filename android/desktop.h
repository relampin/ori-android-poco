#pragma once
// One 16:9 logical surface. The mobile presenter owns scaling to the physical display.
enum { DISP_ID=0x4100 };
static int32_t DISP_W=1280, DISP_H=720;
#define USER(name) void I_user32_dll_##name(CPU *c)
USER(GetSystemMetrics) {
    switch((int)A0) {
    case 0: case 16: case 61: case 78: RET(DISP_W); break;
    case 1: case 17: case 62: case 79: RET(DISP_H); break;
    case 80: case 81: RET(1); break;
    case 76: case 77: case 19: case 23: case 43: case 67: case 0x1000: RET(0); break;
    default: RET(0); break;
    }
}
static int display_intersects(uint64_t r) {
    return (int32_t)rd32(r)<DISP_W && (int32_t)rd32(r+4)<DISP_H &&
           (int32_t)rd32(r+8)>0 && (int32_t)rd32(r+12)>0;
}
static void display_rect(uint64_t p) {
    wr64(p,0); wr32(p+8,DISP_W); wr32(p+12,DISP_H);
}
USER(MonitorFromPoint) {
    RET((A1 || ((uint32_t)A0<DISP_W && (uint32_t)(A0>>32)<DISP_H)) ? DISP_ID:0);
}
USER(MonitorFromRect) { RET((A1 || (A0 && display_intersects(A0)))?DISP_ID:0); }
USER(MonitorFromWindow) { RET(A0 || A1 ? DISP_ID:0); }
static void display_info(CPU *c,int wide) {
    if(A0!=DISP_ID || !A1) { guest_local.last_error=1461; RET(0); return; }
    unsigned size=rd32(A1);
    if(size!=40 && size!=(wide?104:72)) {guest_local.last_error=87; RET(0); return;}
    display_rect(A1+4); display_rect(A1+20); wr32(A1+36,1);
    if(size>40) {
        memset(PTR(A1+40),0,size-40);
        if(wide) memcpy(PTR(A1+40),u"\\\\.\\DISPLAY1",26);
        else memcpy(PTR(A1+40),"\\\\.\\DISPLAY1",13);
    }
    RET(1);
}
USER(GetMonitorInfoW) {display_info(c,1);}
USER(GetMonitorInfoA) {display_info(c,0);}
USER(EnumDisplayMonitors) {
    if(A0 || !A2) boot_stop(BAD_STATE,"monitor DC or callback",c->fn,A0);
    if(A1 && !display_intersects(A1)) {RET(1); return;}
    CPU saved=*c;
    uint64_t proc=A2,arg=A3,clip=A1;
    c->rsp=(c->rsp-128)&~15ull;
    uint64_t rect=c->rsp+48;
    display_rect(rect);
    if(clip) for(unsigned i=0;i<4;i++) {
        int v=rd32(clip+4*i),edge=rd32(rect+4*i);
        if(i<2?v>edge:v<edge) wr32(rect+4*i,v);
    }
    c->rcx=DISP_ID; c->rdx=0; c->r8=rect; c->r9=arg;
    PUSH(c,0); call_ind_slow(c,proc);
    unsigned ok=c->rax;
    *c=saved; RET(ok!=0);
}

static const char display_name[]="\\\\.\\DISPLAY1";
static int display_match(uint64_t p,int wide) {
    if(!p) return 1;
    for(unsigned i=0;i<sizeof display_name;i++)
        if((wide?rd16(p+2*i):rd8(p+i))!=display_name[i]) return 0;
    return 1;
}
static void display_string(uint64_t p,const char *text,int wide) {
    for(unsigned i=0;text[i];i++) {
        if(wide) wr16(p+2*i,text[i]); else wr8(p+i,text[i]);
    }
}
static void display_devices(CPU *c,int wide) {
    unsigned size=wide?840:424,step=wide?2:1;
    if(!A2 || rd32(A2)!=size || (unsigned)A1 || !display_match(A0,wide)) { RET(0); return; }
    memset(PTR(A2+4),0,size-4);
    display_string(A2+4,A0?"\\\\.\\DISPLAY1\\Monitor0":display_name,wide);
    display_string(A2+4+32*step,A0?"POCO X6 Pro":"Mali-G615 MC6",wide);
    wr32(A2+4+160*step,A0?3:5);
    RET(1);
}
USER(EnumDisplayDevicesA) { display_devices(c,0); }
USER(EnumDisplayDevicesW) { display_devices(c,1); }
static void display_settings(CPU *c,int wide) {
    unsigned start=wide?64:32,size=wide?220:156,offset=wide?168:104;
    int index=(int)A1;
    if(!A2 || rd16(A2+start+4)!=size || index>0 || index< -2 || !display_match(A0,wide)) { RET(0); return; }
    memset(PTR(A2),0,size);
    display_string(A2,display_name,wide);
    wr16(A2+start,0x401); wr16(A2+start+4,size); wr32(A2+start+8,0x5c0020);
    wr32(A2+offset,32); wr32(A2+offset+4,DISP_W); wr32(A2+offset+8,DISP_H);
    wr32(A2+offset+16,60);
    RET(1);
}
USER(EnumDisplaySettingsA) { display_settings(c,0); }
USER(EnumDisplaySettingsW) { display_settings(c,1); }
USER(EnumDisplaySettingsExA) { display_settings(c,0); }
USER(EnumDisplaySettingsExW) { display_settings(c,1); }

// A virtual desktop with borderless client rectangles. Handles live only in
// the translated guest. No Win32 pointer is used as an Android surface.
enum { DESKTOP_ID=0x4110, WINDOW_BASE=0x4200, CLASS_BASE=0xc100 };
typedef struct { uint16_t name[256]; uint64_t proc,instance; unsigned extra; } WindowClass;
typedef struct {
    WindowClass *cls;
    uint64_t proc,userdata,parent,instance,id;
    int x,y,w,h;
    uint32_t style,ex;
    unsigned char extra[256];
} Window;
static WindowClass classes[16];
static Window windows[16];
static uint64_t foreground,focus;
static Window *window_at(uint64_t h) {
    return (h-WINDOW_BASE<16 && windows[h-WINDOW_BASE].cls)?&windows[h-WINDOW_BASE]:NULL;
}
static WindowClass *find_class(uint64_t p) {
    if(p<=65535) return p-CLASS_BASE<16 && classes[p-CLASS_BASE].proc ? &classes[p-CLASS_BASE] : NULL;
    for(unsigned i=0;i<16;i++) if(classes[i].proc) {
        for(unsigned j=0;j<256;j++) {
            uint16_t a=classes[i].name[j],b=rd16(p+j*2);
            if(a>='A' && a<='Z') a+=32;
            if(b>='A' && b<='Z') b+=32;
            if(a!=b) break;
            if(!a) return &classes[i];
        }
    }
    return NULL;
}
static void register_class(CPU *c,int ex) {
    uint64_t p=A0;
    if(!p || (ex && rd32(p)!=80)) {guest_local.last_error=87; RET(0); return;}
    uint64_t name=rd64(p+64),proc=rd64(p+8);
    unsigned extra=rd32(p+20);
    if(!proc || name<=65535 || !rd16(name) || extra>256) {guest_local.last_error=87; RET(0); return;}
    if(find_class(name)) {guest_local.last_error=1410; RET(0); return;}
    for(unsigned i=0;i<16;i++) if(!classes[i].proc) {
        WindowClass *k=&classes[i];
        for(unsigned j=0;j<256;j++) {
            k->name[j]=rd16(name+j*2);
            if(!k->name[j]) {
                k->proc=proc; k->instance=rd64(p+24); k->extra=extra;
                RET(CLASS_BASE+i); return;
            }
        }
        guest_local.last_error=87; RET(0); return;
    }
    guest_local.last_error=8; RET(0);
}
USER(RegisterClassW) {register_class(c,0);}
USER(RegisterClassExW) {register_class(c,1);}
USER(UnregisterClassW) {
    WindowClass *k=find_class(A0);
    if(!k || k->instance!=A1) {guest_local.last_error=1411; RET(0); return;}
    for(int i=0;i<16;i++) if(windows[i].cls==k) {guest_local.last_error=1412; RET(0); return;}
    memset(k,0,sizeof *k); RET(1);
}
static uint64_t notify_window(CPU *c,uint64_t h,unsigned msg,uint64_t a,uint64_t b) {
    Window *w=window_at(h);
    if(!w) {guest_local.last_error=1400; return 0;}
    CPU saved=*c;
    c->rsp=(c->rsp-64)&~15ull;
    c->rcx=h; c->rdx=msg; c->r8=a; c->r9=b;
    PUSH(c,0); call_ind_slow(c,w->proc);
    uint64_t result=c->rax; *c=saved; return result;
}
USER(CreateWindowExW) {
    WindowClass *k=find_class(A1);
    if(!k) {guest_local.last_error=1407; RET(0); return;}
    unsigned i=0;
    while(i<16 && windows[i].cls) i++;
    if(i==16) {guest_local.last_error=8; RET(0); return;}
    Window *w=&windows[i];
    uint64_t h=WINDOW_BASE+i;
    *w=(Window){.cls=k,.proc=k->proc,.instance=AN(10),.id=AN(9),.parent=AN(8),
                .x=(int)AN(4),.y=(int)AN(5),.w=(int)AN(6),.h=(int)AN(7),.style=A3,.ex=A0};
    if(w->x==INT32_MIN) w->x=w->y=0;
    if(w->w==INT32_MIN) {w->w=DISP_W; w->h=DISP_H;}
    uint64_t param=AN(11),rsp=c->rsp;
    uint64_t info=c->rsp=(rsp-96)&~15ull;
    memset(PTR(info),0,96);
    wr64(info,param); wr64(info+8,w->instance); wr64(info+16,w->id); wr64(info+24,w->parent);
    wr32(info+32,w->h); wr32(info+36,w->w); wr32(info+40,w->y); wr32(info+44,w->x);
    wr32(info+48,w->style); wr64(info+56,A2); wr64(info+64,A1); wr32(info+72,A0);
    if(!notify_window(c,h,0x81,0,info) || (int)notify_window(c,h,1,0,info)==-1) {
        if(w->cls) notify_window(c,h,0x82,0,0);
        memset(w,0,sizeof *w); c->rsp=rsp; RET(0); return;
    }
    c->rsp=rsp;
    if(w->style&0x10000000u) foreground=focus=h;
    RET(h);
}
USER(DefWindowProcW) { RET((unsigned)A1==0x81 || (unsigned)A1==0x84); }
USER(SendMessageW) { RET(notify_window(c,A0,A1,A2,A3)); }
USER(GetDesktopWindow) {RET(DESKTOP_ID);}
USER(GetActiveWindow) {RET(foreground);}
static void focus_window(CPU *c,uint64_t h){
    uint64_t old=focus;
    if(h==old)return;
    focus=h;
    if(old) notify_window(c,old,8,h,0);
    if(h) notify_window(c,h,7,old,0);
}
static void activate_window(CPU *c,uint64_t h){
    uint64_t old=foreground;
    if(old!=h) {
        foreground=h;
        if(old) notify_window(c,old,6,0,h);
        if(h) notify_window(c,h,6,1,old);
    }
    focus_window(c,h);
}
USER(SetFocus) {
    if(A0 && !window_at(A0)){guest_local.last_error=1400;RET(0);return;}
    uint64_t old=focus;focus_window(c,A0);RET(old);
}
USER(SetForegroundWindow) {
    if(!window_at(A0)){guest_local.last_error=1400;RET(0);return;}
    activate_window(c,A0); RET(1);
}
static void show_window(CPU *c,Window *w,uint64_t h,unsigned mode){
    unsigned was=w->style,visible=mode!=0;
    if(visible) w->style|=0x10000000u; else w->style&=~0x10000000u;
    if(mode==2 || mode==6 || mode==7 || mode==11) w->style|=0x20000000u;
    else if(mode==1 || mode==9 || mode==3) w->style&=~0x20000000u;
    if((was^w->style)&0x10000000u) notify_window(c,h,24,visible,0);
    if(!visible || (w->style&0x20000000u)){
        if(foreground==h) activate_window(c,0);
    } else if(mode!=4 && mode!=8) activate_window(c,h);
}
USER(ShowWindow) {
    Window *w=window_at(A0);
    if(!w){guest_local.last_error=1400;RET(0);return;}
    int was=!!(w->style&0x10000000u);
    show_window(c,w,A0,A1);RET(was);
}
USER(SetWindowPos) {
    Window *w=window_at(A0);
    if(!w){guest_local.last_error=1400;RET(0);return;}
    unsigned flags=AN(6);
    unsigned move=!(flags&2) && ((int)A2!=w->x || (int)A3!=w->y);
    unsigned size=!(flags&1) && ((int)AN(4)!=w->w || (int)AN(5)!=w->h);
    if(move){w->x=A2;w->y=A3;}
    if(size){w->w=AN(4);w->h=AN(5);}
    if(flags&0xc0) show_window(c,w,A0,(flags&0x80)?0:(flags&16)?8:5);
    if(move) notify_window(c,A0,3,0,(uint16_t)w->x|((uint32_t)(uint16_t)w->y<<16));
    if(size) notify_window(c,A0,5,0,(uint16_t)w->w|((uint32_t)(uint16_t)w->h<<16));
    RET(1);
}
USER(UpdateWindow) { RET(window_at(A0)!=NULL); }
USER(ValidateRect) { RET(!A0 || window_at(A0)!=NULL); }
USER(EnableWindow) {
    Window *w=window_at(A0);if(!w){RET(0);return;}
    unsigned disabled=!!(w->style&0x08000000);
    if(A1) w->style&=~0x08000000u;else w->style|=0x08000000u;
    RET(disabled);
}
USER(GetFocus) {RET(focus);}
USER(IsWindow) {RET(A0==DESKTOP_ID || window_at(A0));}
USER(GetParent) {Window *w=window_at(A0); RET(w?w->parent:0);}
// One touchscreen pointer in the borderless guest client area.
static struct { uint64_t hwnd; unsigned flags,delay,since,leave; } tracking;
USER(DestroyWindow) {
    Window *w=window_at(A0);
    if(!w) {guest_local.last_error=1400; RET(0); return;}
    notify_window(c,A0,2,0,0); notify_window(c,A0,0x82,0,0);
    if(tracking.hwnd==A0)memset(&tracking,0,sizeof tracking);
    if(foreground==A0) foreground=0;
    if(focus==A0) focus=0;
    memset(w,0,sizeof *w); RET(1);
}
static void window_rect(CPU *c,int client) {
    if(!A1) {guest_local.last_error=87; RET(0); return;}
    if(A0==DESKTOP_ID) {display_rect(A1); RET(1); return;}
    Window *w=window_at(A0);
    if(!w) {guest_local.last_error=1400; RET(0); return;}
    uint32_t x=client?0:w->x,y=client?0:w->y;
    wr32(A1,x); wr32(A1+4,y); wr32(A1+8,x+w->w); wr32(A1+12,y+w->h);
    RET(1);
}
USER(GetClientRect) {window_rect(c,1);}
USER(GetWindowRect) {window_rect(c,0);}
USER(AdjustWindowRectEx) {RET(A0 && !A2);}

// Cursor and icon resources are not loaded from the host desktop.
USER(LoadIconA) {guest_local.last_error=1813;RET(0);}
USER(LoadIconW) {guest_local.last_error=1813;RET(0);}
USER(LoadCursorA) {guest_local.last_error=1813;RET(0);}
USER(LoadCursorW) {guest_local.last_error=1813;RET(0);}
static uint64_t cursor, capture;
static int cursor_visibility;
USER(ShowCursor) {cursor_visibility+=A0?1:-1; RET((uint32_t)cursor_visibility);}
USER(SetCursor) {uint64_t old=cursor; cursor=A0; RET(old);}
USER(SetCapture) {uint64_t old=capture; if(window_at(A0)) capture=A0; RET(old);}
USER(ReleaseCapture) {capture=0; RET(1);}
// This Android input provider has no Win32 raw HID devices. A touch
// cursor and translated key events are independent of raw input.
static int32_t pointer_x=640,pointer_y=360;
static int32_t clip_bounds[4]={0,0,1280,720};
// Called once before Unity starts. The default guest desktop stays at 720p.
void ori_full_hd(void) {
    DISP_W=clip_bounds[2]=1920;
    DISP_H=clip_bounds[3]=1080;
    pointer_x=DISP_W/2;
    pointer_y=DISP_H/2;
}
static void move_pointer(int32_t x,int32_t y){
    pointer_x=x<clip_bounds[0]?clip_bounds[0]:x>=clip_bounds[2]?clip_bounds[2]-1:x;
    pointer_y=y<clip_bounds[1]?clip_bounds[1]:y>=clip_bounds[3]?clip_bounds[3]-1:y;
}
USER(GetRawInputDeviceList) {
    if(!A1 || (unsigned)A2!=16) {guest_local.last_error=87;RET(0xffffffffu);return;}
    wr32(A1,0);RET(0);
}
typedef struct {uint16_t page,usage; uint32_t flags; uint64_t hwnd;} RawSubscription;
static RawSubscription subscriptions[32];
USER(RegisterRawInputDevices) {
    if(!A0 || !A1 || (unsigned)A2!=16) {guest_local.last_error=87;RET(0);return;}
    if(A1>32) {guest_local.last_error=87;RET(0);return;}
    RawSubscription pending[32];
    memcpy(pending,subscriptions,sizeof pending);
    for(unsigned i=0;i<A1;i++) {
        RawSubscription item;
        memcpy(&item,PTR(A0+i*16),16);
        if(!item.page || (item.hwnd && ((item.flags&1) || !window_at(item.hwnd)))) {
            guest_local.last_error=87;RET(0);return;
        }
        RawSubscription *slot=NULL;
        for(unsigned j=0;j<32;j++){
            if(!slot && !pending[j].page) slot=pending+j;
            if(pending[j].page==item.page && pending[j].usage==item.usage){slot=pending+j;break;}
        }
        if(!slot){guest_local.last_error=8;RET(0);return;}
        *slot=(item.flags&1)?(RawSubscription){0}:item;
    }
    memcpy(subscriptions,pending,sizeof pending);
    RET(1);
}
USER(GetCursorPos) {
    if(!A0) {guest_local.last_error=87;RET(0);return;}
    wr32(A0,pointer_x);wr32(A0+4,pointer_y);RET(1);
}
USER(SetCursorPos) { move_pointer(A0,A1);RET(1); }
USER(ClipCursor) {
    int32_t b[4]={0,0,DISP_W,DISP_H};
    if(A0) memcpy(b,PTR(A0),16);
    if(b[0]>=b[2] || b[1]>=b[3]) {guest_local.last_error=87;RET(0);return;}
    memcpy(clip_bounds,b,16);
    move_pointer(pointer_x,pointer_y);RET(1);
}
// Accessibility settings are private to the virtual desktop.
static unsigned mouse_trails,access_flags[3];
USER(SystemParametersInfoW) {
    unsigned op=A0;
    if(op==0x5d){mouse_trails=(unsigned)A1;RET(1);return;}
    if(!A2) {guest_local.last_error=87;RET(0);return;}
    if(op==0x5e){wr32(A2,mouse_trails);RET(1);return;}
    if(op==0x30){display_rect(A2);RET(1);return;}
    if(op==0x70){wr32(A2,10);RET(1);return;}
    if(op==3){wr32(A2,0);wr32(A2+4,0);wr32(A2+8,0);RET(1);return;}
    if(op==0x10 || op==0x46){wr32(A2,0);RET(1);return;}
    if(op>=0x32 && op<=0x35 || op==0x3a || op==0x3b){
        unsigned index=op<0x34?0:op<0x36?1:2, size=index?8:24;
        if(rd32(A2)!=size){guest_local.last_error=87;RET(0);return;}
        if(op&1) access_flags[index]=rd32(A2+4);
        else {
            memset(PTR(A2+4),0,size-4);
            wr32(A2+4,access_flags[index]);
        }
        RET(1);return;
    }
    guest_local.last_error=87;RET(0);
}
USER(GetKeyboardLayoutNameW) {
    if(!A0){guest_local.last_error=87;RET(0);return;}
    memcpy(PTR(A0),u"00000416",18);RET(1);
}
USER(GetForegroundWindow) {RET(foreground);}
static void convert_client_point(CPU *c,int direction){
    Window *w=window_at(A0);
    if(!A1 || (!w && A0!=DESKTOP_ID)){guest_local.last_error=1400;RET(0);return;}
    if(w){
        wr32(A1,rd32(A1)+direction*(uint32_t)w->x);
        wr32(A1+4,rd32(A1+4)+direction*(uint32_t)w->y);
    }
    RET(1);
}
USER(ScreenToClient) {convert_client_point(c,-1);}
USER(ClientToScreen) {convert_client_point(c,1);}
static uint32_t device_notifications;
USER(RegisterDeviceNotificationW) {
    if(!window_at(A0) || !A1 || rd32(A1)<12 || (A2&1)) {guest_local.last_error=87;RET(0);return;}
    for(unsigned i=0;i<32;i++) if(!(device_notifications&(1u<<i))){
        device_notifications|=1u<<i; RET(0x5100+i);return;
    }
    guest_local.last_error=8;RET(0);
}
USER(UnregisterDeviceNotification) {
    if(A0-0x5100>=32 || !(device_notifications&(1u<<(A0-0x5100)))){guest_local.last_error=6;RET(0);return;}
    device_notifications&=~(1u<<(A0-0x5100)); RET(1);
}
void I_hid_dll_HidD_GetHidGuid(CPU *c){
    static const uint8_t id[]={0xb2,0x55,0x1e,0x4d,0x6f,0xf1,0xcf,0x11,0x88,0xcb,0x00,0x11,0x11,0x00,0x00,0x30};
    if(A0) memcpy(PTR(A0),id,16);
}
// FormatMessageW's string source uses numbered inserts, not printf's ABI.
// The guest supplies a pointer to a Win64 va_list or an array of 8-byte slots.
static int format_wide_inserts(uint16_t *out,uint64_t source,uint64_t arguments,unsigned flags){
    if(!source || (flags&0x1800))return -87;
    unsigned len=0,i=0;
    #define EMIT_W(ch) do { if(len>=32767)return -234;out[len++]=(ch); } while(0)
    #define FMT_CHAR(pos) rd16(source+2ull*(pos))
    while(i<32768){
        uint16_t ch=FMT_CHAR(i++);
        if(!ch)break;
        if(ch!='%' || (flags&0x200)){EMIT_W(ch);continue;}
        ch=FMT_CHAR(i++);
        if(!ch || ch=='0')break;
        if(ch<'1' || ch>'9'){
            if(ch=='n'){EMIT_W('\r');EMIT_W('\n');}
            else EMIT_W(ch=='r'?'\r':ch=='t'?'\t':ch=='b'?' ':ch);
            continue;
        }
        unsigned key=ch-'0';
        ch=FMT_CHAR(i);
        if(ch>='0' && ch<='9'){key=key*10+ch-'0';i++;}
        unsigned spec='s',width=0,zero=0,alt=0;
        if(FMT_CHAR(i)=='!'){
            i++;
            if(FMT_CHAR(i)=='#'){alt=1;i++;}
            if(FMT_CHAR(i)=='0'){zero=1;i++;}
            while((ch=FMT_CHAR(i))>='0' && ch<='9'){
                width=width*10+ch-'0';i++;
                if(width>32767)return -234;
            }
            if(FMT_CHAR(i)=='l')i++;
            spec=FMT_CHAR(i++);
            if(!spec || FMT_CHAR(i++)!='!')return -87;
        }
        if(!arguments)return -87;
        uint64_t slots=(flags&0x2000)?arguments:rd64(arguments);
        if(!slots)return -87;
        uint64_t value=rd64(slots+8ull*(key-1));
        if(spec=='s'){
            if(!value){const char *nullstr="(null)";while(*nullstr)EMIT_W(*nullstr++);}
            else for(unsigned j=0;(ch=rd16(value+j*2ull));j++)EMIT_W(ch);
        }else if(spec=='u'||spec=='d'||spec=='i'||spec=='x'||spec=='X'){
            unsigned radix=(spec=='x'||spec=='X')?16:10;
            uint32_t number=(uint32_t)value;
            unsigned negative=(spec=='d'||spec=='i') && (int32_t)number<0;
            unsigned prefix=alt && radix==16 && number;
            if(negative)number=0u-number;
            const char *digits=spec=='X'?"0123456789ABCDEF":"0123456789abcdef";
            char rev[10];unsigned n=0;
            do{rev[n++]=digits[number%radix];number/=radix;}while(number);
            unsigned used=n+negative+2*prefix;
            if(!zero)while(used<width){EMIT_W(' ');used++;}
            if(negative)EMIT_W('-');
            if(prefix){EMIT_W('0');EMIT_W(spec);}
            while(used<width){EMIT_W('0');used++;}
            while(n)EMIT_W(rev[--n]);
        }else return -87;
    }
    #undef FMT_CHAR
    #undef EMIT_W
    if(i>32768)return -234;
    out[len]=0;
    return (int)len;
}
K(FormatMessageW) {
    if(A0&0x400){
        // The compatibility thread runs cooperatively without yielding here.
        static uint16_t scratch[32768];
        uint64_t dst=AN(4);
        unsigned cap=(unsigned)AN(5);
        if(!dst){guest_local.last_error=87;RET(0);return;}
        int n=format_wide_inserts(scratch,A1,AN(6),(unsigned)A0);
        if(n<0){guest_local.last_error=(unsigned)-n;RET(0);return;}
        unsigned need=(unsigned)n+1;
        if(A0&0x100){
            if(cap>32768){guest_local.last_error=8;RET(0);return;}
            uint64_t p=allocate(c,2*(cap>need?cap:need));
            wr64(dst,p);dst=p;
        }else if(cap<need){guest_local.last_error=122;RET(0);return;}
        memcpy(PTR(dst),scratch,need*2);
        RET(n);return;
    }
    const char *msg=NULL;
    if(A0&0x1000) switch((unsigned)A2){
        case 0:msg="Success.";break;
        case 2:msg="File not found.";break;
        case 5:msg="Access denied.";break;
        case 6:msg="Invalid handle.";break;
        case 50:msg="Operation not supported.";break;
        case 87:msg="Invalid parameter.";break;
        case 126:msg="Module not found.";break;
        case 127:msg="Procedure not found.";break;
    }
    if(!msg || !AN(4)){guest_local.last_error=317;RET(0);return;}
    unsigned n=0,cap=(unsigned)AN(5);
    while(msg[n]) n++;
    uint64_t dst=AN(4);
    if(A0&0x100){
        if(cap>32768){guest_local.last_error=8;RET(0);return;}
        uint64_t p=allocate(c,2*(cap>n?cap:n+1));
        wr64(dst,p);dst=p;
    } else if(cap<=n){guest_local.last_error=122;RET(0);return;}
    for(unsigned i=0;i<=n;i++) wr16(dst+i*2,msg[i]);
    RET(n);
}
// One producer on the Android UI thread, one consumer on the guest GUI thread.
// Reserve a slot for the matching button release even during a long drag.
typedef struct { unsigned x,y,msg,ms; } PointerEvent;
static PointerEvent touches[64];
static unsigned touch_in,touch_out,touch_drag,mouse_down,mouse_pressed;
void push_pointer(unsigned x,unsigned y,unsigned action,unsigned ms) {
    unsigned in=__atomic_load_n(&touch_in,__ATOMIC_RELAXED);
    unsigned used=in-__atomic_load_n(&touch_out,__ATOMIC_ACQUIRE);
    if(action>2 || used>=64 || (action!=2 && used>=63))return;
    if(!action){
        if(touch_drag)return;
        touch_drag=1;
    } else if(!touch_drag)return;
    if(action==2)touch_drag=0;
    touches[in%64]=(PointerEvent){x<DISP_W?x:DISP_W-1,y<DISP_H?y:DISP_H-1,
        action==0?0x201u:action==1?0x200u:0x202u,ms};
    __atomic_store_n(&touch_in,in+1,__ATOMIC_RELEASE);
}
static unsigned pointer_pending(void){
    return __atomic_load_n(&touch_out,__ATOMIC_RELAXED)!=__atomic_load_n(&touch_in,__ATOMIC_ACQUIRE);
}
static unsigned last_input_ms;
USER(TrackMouseEvent) {
    // Win64 TRACKMOUSEEVENT uses a pointer-sized HWND at offset 8.
    if(!A0 || rd32(A0)!=24){guest_local.last_error=87;RET(0);return;}
    unsigned flags=rd32(A0+4);
    if(flags&0x40000000u){
        wr32(A0+4,tracking.flags);
        wr64(A0+8,tracking.flags?tracking.hwnd:0);
        wr32(A0+16,tracking.flags?tracking.delay:0);
        RET(1);return;
    }
    uint64_t h=rd64(A0+8);
    if(!h || (h!=guest_window && !window_at(h))){guest_local.last_error=1400;RET(0);return;}
    if((flags&~0x80000003u) || !(flags&3)){guest_local.last_error=87;RET(0);return;}
    if(flags&0x80000000u){
        if(h==tracking.hwnd){
            tracking.flags&=~(flags&3);
            if(flags&2)tracking.leave=0;
        }
    }else{
        if(h!=tracking.hwnd)memset(&tracking,0,sizeof tracking);
        tracking.hwnd=h;
        tracking.flags|=flags;
        if(flags&1){
            unsigned ms=rd32(A0+16);
            tracking.delay=(!ms || ms==0xffffffffu)?400:ms;
            tracking.since=(unsigned)(host_ticks()/1000000);
        }
    }
    RET(1);
}
static int tracked_message(CPU *c){
    if(active_worker || !A0 || !tracking.flags || (A1 && A1!=tracking.hwnd))return 0;
    unsigned msg=0,ms=last_input_ms;
    if(tracking.leave)msg=0x2a3; // WM_MOUSELEAVE
    else if(mouse_down && (tracking.flags&1) && !pointer_pending()){
        ms=(unsigned)(host_ticks()/1000000);
        if(ms-tracking.since>=tracking.delay)msg=0x2a1; // WM_MOUSEHOVER
    }
    if(!msg || ((A2 || A3) && (msg<(unsigned)A2 || msg>(unsigned)A3)))return 0;
    memset(PTR(A0),0,48);
    wr64(A0,tracking.hwnd);wr32(A0+8,msg);wr32(A0+32,ms);
    wr32(A0+36,pointer_x);wr32(A0+40,pointer_y);
    if(msg==0x2a1){
        Window *w=window_at(tracking.hwnd);
        unsigned x=pointer_x-(w?w->x:0),y=pointer_y-(w?w->y:0);
        wr64(A0+16,mouse_down);wr64(A0+24,(x&65535u)|(y<<16));
    }
    if(AN(4)&1){
        if(msg==0x2a3)memset(&tracking,0,sizeof tracking);
        else tracking.flags&=~1u;
    }
    return 1;
}
static int next_pointer(CPU *c){
    if(tracked_message(c))return 1;
    uint64_t h=capture?capture:guest_window;
    if(active_worker || !A0 || !h || (A1 && A1!=h) || !pointer_pending())return 0;
    unsigned index=__atomic_load_n(&touch_out,__ATOMIC_RELAXED);
    PointerEvent p=touches[index%64];
    if((A2 || A3) && (p.msg<(unsigned)A2 || p.msg>(unsigned)A3))return 0;
    Window *w=window_at(h);
    unsigned x=w?w->x+p.x:p.x,y=w?w->y+p.y:p.y;
    memset(PTR(A0),0,48);
    wr64(A0,h);wr32(A0+8,p.msg);wr64(A0+16,p.msg!=0x202);
    wr64(A0+24,p.x|(p.y<<16));wr32(A0+32,p.ms);
    wr32(A0+36,x);wr32(A0+40,y);
    if(AN(4)&1){
        last_input_ms=p.ms;
        move_pointer(x,y);
        mouse_down=p.msg!=0x202;
        if(p.msg==0x201)mouse_pressed=1;
        if(tracking.flags && tracking.hwnd==h){
            if(!mouse_down){
                tracking.flags&=~1u;
                tracking.leave=(tracking.flags&2)!=0;
            }else if(tracking.flags&1)tracking.since=(unsigned)(host_ticks()/1000000);
        }
        __atomic_store_n(&touch_out,index+1,__ATOMIC_RELEASE);
    }
    return 1;
}
#include "keyboard.h"
USER(TranslateMessage) {RET(0);}
USER(DispatchMessageW) {
    uint64_t p=A0;
    if(!p || !window_at(rd64(p))){RET(0);return;}
    uint64_t result=notify_window(c,rd64(p),rd32(p+8),rd64(p+16),rd64(p+24));
    RET(result);
}
USER(DispatchMessageA) {I_user32_dll_DispatchMessageW(c);}
USER(GetDC) {RET(!A0 || A0==DESKTOP_ID || window_at(A0)?0x4900:0);}
USER(ReleaseDC) {RET(A1==0x4900);}
#include "cursor_gdi.h"
void I_gdi32_dll_GetDeviceCaps(CPU *c) {
    if(A0!=0x4900) {RET(0);return;}
    switch((int)A1) {
        case 2: case 14: RET(1);break;
        case 8: case 118: RET(DISP_W);break;
        case 10: case 117: RET(DISP_H);break;
        case 12: RET(32);break;
        case 88: case 90: RET(96);break;
        case 116: RET(60);break;
        default: RET(0);
    }
}

// No Windows IME is installed.
// The on-screen gamepad delivers key events, with no Windows IME or composition data.
void I_imm32_dll_ImmGetCompositionStringW(CPU *c) {RET(0xffffffffu);} // IMM_ERROR_NODATA
void I_imm32_dll_ImmGetConversionStatus(CPU *c) {RET(0);}
void I_imm32_dll_ImmSetCompositionStringW(CPU *c) {RET(0);}
void I_imm32_dll_ImmSetOpenStatus(CPU *c) {RET(0);}
void I_imm32_dll_ImmAssociateContextEx(CPU *c) {RET(0);}
void I_imm32_dll_ImmGetContext(CPU *c) {RET(0);}
void I_imm32_dll_ImmAssociateContext(CPU *c) {RET(0);}
void I_imm32_dll_ImmReleaseContext(CPU *c) {RET(0);}
static void window_long(CPU *c,int write,int bytes) {
    Window *w=window_at(A0);
    int index=(int)A1;
    if(!w) {guest_local.last_error=1400; RET(0); return;}
    uint64_t v=bytes==4?(uint32_t)A2:A2,old;
    switch(index) {
#define WINDOW_SLOT(i,member) case i: old=w->member; if(write) w->member=v;break
        WINDOW_SLOT(-4,proc);
        WINDOW_SLOT(-6,instance);
        WINDOW_SLOT(-8,parent);
        WINDOW_SLOT(-12,id);
        WINDOW_SLOT(-16,style);
        WINDOW_SLOT(-20,ex);
        WINDOW_SLOT(-21,userdata);
#undef WINDOW_SLOT
        default:
            if(index<0 || (unsigned)index+bytes>w->cls->extra) {guest_local.last_error=1413;RET(0);return;}
            old=0; memcpy(&old,w->extra+index,bytes);
            if(write) memcpy(w->extra+index,&v,bytes);
    }
    RET(bytes==4?(uint32_t)old:old);
}
USER(GetWindowLongPtrA) {window_long(c,0,8);}
USER(GetWindowLongPtrW) {window_long(c,0,8);}
USER(SetWindowLongPtrA) {window_long(c,1,8);}
USER(SetWindowLongPtrW) {window_long(c,1,8);}
USER(GetWindowLongA) {window_long(c,0,4);}
USER(SetWindowLongA) {window_long(c,1,4);}
USER(IsWindowVisible) {Window *w=window_at(A0);RET(w && (w->style&0x10000000));}
USER(IsIconic) {Window *w=window_at(A0);RET(w && (w->style&0x20000000));}

static uint16_t titles[16][512];
USER(SetWindowTextW) {
    if(!window_at(A0)) {guest_local.last_error=1400;RET(0);return;}
    uint16_t *t=titles[A0-WINDOW_BASE];
    unsigned i=0;
    if(A1) while(i<511 && (t[i]=rd16(A1+2*i))) i++;
    t[i]=0; RET(1);
}
USER(GetWindowPlacement) {
    Window *w=window_at(A0);
    if(!w || !A1 || rd32(A1)!=44) {RET(0);return;}
    wr32(A1+4,0);wr32(A1+8,(w->style&0x10000000)?1:0);
    memset(PTR(A1+12),255,16);
    wr32(A1+28,w->x);wr32(A1+32,w->y);
    wr32(A1+36,(unsigned)w->x+w->w);wr32(A1+40,(unsigned)w->y+w->h);
    RET(1);
}
USER(EnumWindows) {
    for(int i=0;i<16;i++) if(windows[i].cls && !windows[i].parent) {
        CPU saved=*c;
        uint64_t proc=A0;
        c->rsp=(c->rsp-64)&~15ull; c->rcx=WINDOW_BASE+i;
        PUSH(c,0); call_ind_slow(c,proc);
        unsigned ok=c->rax;
        *c=saved;
        if(!ok) {RET(0);return;}
    }
    RET(1);
}

// Version compatibility for the isolated x64 process.
K(VerSetConditionMask) {
    unsigned f=(unsigned)A1&255;
    if(!f || !(A2&7)) {RET(A0);return;}
    unsigned k=31-__builtin_clz(f);
    RET(A0|((A2&7)<<(3*k)));
}
K(GetVersionExW) {
    if(!A0 || (rd32(A0)!=276 && rd32(A0)!=284)){guest_local.last_error=87;RET(0);return;}
    unsigned len=rd32(A0);
    memset(PTR(A0+4),0,len-4);wr32(A0+4,10);wr32(A0+12,19045);wr32(A0+16,2);
    if(len==284) wr8(A0+282,1);
    RET(1);
}
static int version_predicate(unsigned actual,unsigned want,unsigned op){
    switch(op) {
    case 1:return actual==want;case 2:return actual>want;case 3:return actual>=want;
    case 4:return actual<want;case 5:return actual<=want;
    case 6:return (actual&want)==want;case 7:return (actual&want)!=0;
    default:return 0;
    }
}
static void verify_version(CPU *c,unsigned ext) {
    if(!A0 || !A1 || !A2 || rd32(A0)!=ext+8){guest_local.last_error=87;RET(0);return;}
    unsigned want[]={rd32(A0+8),rd32(A0+4),rd32(A0+12),rd32(A0+16),rd16(A0+ext+2),rd16(A0+ext),rd16(A0+ext+4),rd8(A0+ext+6)};
    static const unsigned actual[]={0,10,19045,2,0,0,0,1},order[]={1,0,5,4,2,3,6,7};
    int decided=0,ok=1;
    for(unsigned j=0;j<8;j++){
        unsigned k=order[j];
        if(!(A1&(1u<<k)) || (decided && j<4)) continue;
        unsigned op=(A2>>(3*k))&7;
        if(j<4 && actual[k]==want[k] && op>=1 && op<=5) {
            ok=op!=2 && op!=4;continue;
        }
        if(j<4) decided=1;
        if(!version_predicate(actual[k],want[k],op)){ok=0;break;}
        if(j<4) ok=1;
    }
    if(!ok) guest_local.last_error=1150;
    RET(ok);
}
K(VerifyVersionInfoA) {verify_version(c,148);}
K(VerifyVersionInfoW) {verify_version(c,276);}

static unsigned quit_pending,quit_value;
USER(PostQuitMessage) {quit_pending=1; quit_value=(uint32_t)A0;}
USER(PeekMessageW) {
    sound_pump(c,0);
    if(!quit_pending || !A0) { int found=next_input(c);RET(found);return; }
    memset(PTR(A0),0,48);wr32(A0+8,0x12);wr64(A0+16,quit_value);
    if(AN(4)&1) quit_pending=0;
    RET(1);
}
USER(PeekMessageA) {I_user32_dll_PeekMessageW(c);}
USER(MsgWaitForMultipleObjects) {
    unsigned n=(unsigned)A0;
    if(n>63 || (n && !A1)) {guest_local.last_error=87;RET(0xffffffffu);return;}
    if(!A2 && (quit_pending || ((AN(4)&6) && (pointer_pending() || tracking.leave)) || ((AN(4)&1) && key_pending()))) {RET(n);return;}
    if(n==1 && !A2) {
        CPU old=*c;
        c->rcx=rd64(A1);c->rdx=old.r9;
        wait_one(c); unsigned status=c->rax;*c=old;RET(status);return;
    }
    if(!n && (unsigned)A3!=0xffffffffu){RET(258);return;}
    boot_stop(BAD_STATE,"multiwait",c->fn,n);
}
