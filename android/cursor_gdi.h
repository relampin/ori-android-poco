#pragma once
// Win64 cursor objects for the guest desktop. Android owns the touch surface.
// No guest handle can identify a host window, icon, file or mapping.
enum { GDI_BITMAP=1, GDI_DIB=2, GDI_CURSOR=3, GDI_ICON=4, GDI_CAP=128 };
typedef struct {
    uint64_t handle, pixels;
    unsigned kind, width, height, stride, bpp, length, hot_x, hot_y;
    uint32_t compression, masks[3];
    int top_down;
} GuestGdi;
static GuestGdi gdi_slots[GDI_CAP];
static unsigned gdi_generation;
static GuestGdi *gdi_find(uint64_t h) {
    GuestGdi *item=&gdi_slots[h%GDI_CAP];
    return h && item->handle==h ? item : NULL;
}
static GuestGdi *gdi_new(CPU *c,unsigned kind,unsigned len) {
    for(unsigned i=0;i<GDI_CAP;i++){
        GuestGdi *item=&gdi_slots[i];
        if(item->handle)continue;
        if(heap_limit-state.used < 16+block_capacity(len))break;
        uint64_t bits=allocate(c,len);
        uint64_t handle=0x4d000000u|((++gdi_generation&0x1ffffu)<<7)|i;
        *item=(GuestGdi){.handle=handle,.pixels=bits,.kind=kind,.length=len};
        return item;
    }
    guest_local.last_error=8;
    return NULL;
}
static void gdi_delete(CPU *c, unsigned kind) {
    GuestGdi *item=gdi_find(A0);
    if(!item || (item->kind!=kind && !(kind==GDI_BITMAP && item->kind==GDI_DIB))){
        guest_local.last_error=6;RET(0);return;
    }
    Block *b=block(item->pixels);
    if(!b || b->size!=item->length){guest_local.last_error=6;RET(0);return;}
    if(cursor==item->handle)cursor=0;
    release_block(b);
    *item=(GuestGdi){0};
    RET(1);
}
void I_gdi32_dll_DeleteObject(CPU *c){gdi_delete(c,GDI_BITMAP);}
USER(DestroyCursor){gdi_delete(c,GDI_CURSOR);}
USER(DestroyIcon){gdi_delete(c,GDI_ICON);}
void I_gdi32_dll_CreateDIBSection(CPU *c){
    // The Unity cursor uses a 32-bit BITMAPV5HEADER, BI_BITFIELDS and a null section.
    if(A3)wr64(A3,0);
    uint64_t header=A1;
    if((A0 && A0!=0x4900) || !header || !A3 || (unsigned)A2 || AN(4))goto invalid;
    unsigned size=rd32(header);
    if(size!=40 && size!=108 && size!=124)goto invalid;
    unsigned w=rd32(header+4),format=rd32(header+16);
    int h=(int32_t)rd32(header+8);
    if(!w || w>1024 || !h || h < -1024 || h>1024 || rd16(header+12)!=1 ||
        rd16(header+14)!=32 || (format!=0 && format!=3))goto invalid;
    unsigned height=h<0?(unsigned)-h:(unsigned)h;
    GuestGdi *item=gdi_new(c,GDI_DIB,4*w*height);
    if(!item){RET(0);return;}
    item->width=w;item->height=height;item->top_down=h<0;
    item->stride=4*w;item->bpp=32;item->compression=format;
    if(format==3)memcpy(item->masks,PTR(header+40),12);
    wr64(A3,item->pixels);
    RET(item->handle);return;
invalid:
    guest_local.last_error=87;RET(0);
}
void I_gdi32_dll_CreateBitmap(CPU *c){
    unsigned w=A0,h=A1,bpp=A3;
    if(!w || w>1024 || !h || h>1024 || (unsigned)A2!=1 ||
        (bpp!=1 && bpp!=32)){guest_local.last_error=87;RET(0);return;}
    unsigned stride=((w*bpp+15)/16)*2;
    GuestGdi *item=gdi_new(c,GDI_BITMAP,stride*h);
    if(!item){RET(0);return;}
    item->width=w;item->height=h;item->stride=stride;item->bpp=bpp;
    if(AN(4))memcpy(PTR(item->pixels),PTR(AN(4)),item->length);
    RET(item->handle);
}
void I_gdi32_dll_GetObjectA(CPU *c){
    GuestGdi *item=gdi_find(A0);
    if(!item || item->kind>GDI_DIB){guest_local.last_error=6;RET(0);return;}
    unsigned dib=item->kind==GDI_DIB;
    if(!A2){RET(dib?104:32);return;}
    if((int32_t)A1<32){guest_local.last_error=122;RET(0);return;}
    unsigned bytes=dib && (unsigned)A1>=104?104:32;
    uint64_t p=A2;
    memset(PTR(p),0,bytes);
    wr32(p+4,item->width);wr32(p+8,item->height);wr32(p+12,item->stride);
    wr16(p+16,1);wr16(p+18,item->bpp);
    if(dib)wr64(p+24,item->pixels);
    if(bytes==104){
        wr32(p+32,40);wr32(p+36,item->width);
        wr32(p+40,item->top_down?0u-item->height:item->height);
        wr16(p+44,1);wr16(p+46,item->bpp);wr32(p+48,item->compression);
        wr32(p+52,item->length);memcpy(PTR(p+72),item->masks,12);
    }
    RET(bytes);
}
USER(CreateIconIndirect){
    if(!A0){guest_local.last_error=87;RET(0);return;}
    GuestGdi *mask=gdi_find(rd64(A0+16)),*color=gdi_find(rd64(A0+24));
    if(!mask || mask->kind!=GDI_BITMAP || mask->bpp!=1 ||
       !color || color->kind>GDI_DIB || color->bpp!=32 ||
       mask->width!=color->width || mask->height!=color->height){
        guest_local.last_error=87;RET(0);return;
    }
    // Unity deletes both original bitmaps immediately after this call.
    GuestGdi *item=gdi_new(c,rd32(A0)?GDI_ICON:GDI_CURSOR,color->length+mask->length);
    if(!item){RET(0);return;}
    item->width=color->width;item->height=color->height;item->top_down=color->top_down;
    item->bpp=color->bpp;item->stride=color->stride;
    item->hot_x=rd32(A0+4);item->hot_y=rd32(A0+8);
    memcpy(PTR(item->pixels),PTR(color->pixels),color->length);
    memcpy(PTR(item->pixels+color->length),PTR(mask->pixels),mask->length);
    RET(item->handle);
}
