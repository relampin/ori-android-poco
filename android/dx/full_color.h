#pragma once
struct PixelCount {unsigned pixels,lit,inside,litInside,brightInside,invalid;};
// DXGI R11G11B10_FLOAT and the R8G8B8A8 / B8G8R8A8 family only.
// Treat finite RGB >= 1/256 separately from tiny positive values.
// Viewport bounds refer to the current render target, never to texture UVs.
static PixelCount fullColor(const uint8_t *base,unsigned pitch,unsigned w,unsigned h,
                            unsigned format,float left,float top,float width,float height){
    PixelCount c{};
    bool packed=format==26;
    bool rgb8=(format>=27 && format<=29) || format==87 || format==88 || (format>=90 && format<=93);
    if(!base || !w || !h || (!packed && !rgb8) || w>pitch/4 || uint64_t(w)*h>4096*2160)return c;
    c.pixels=w*h;
    for(unsigned y=0;y<h;y++){
        const auto* row=base+uint64_t(y)*pitch;
        bool innerY=y+0.5f>=top && y+0.5f<top+height;
        for(unsigned x=0;x<w;x++){
            uint32_t p;
            __builtin_memcpy(&p,row+4*x,4);
            bool inside=innerY && x+0.5f>=left && x+0.5f<left+width;
            c.inside+=inside;
            bool lit,bright;
            if(packed){
                unsigned r=(p>>6)&31,g=(p>>17)&31,b=p>>27;
                if(r==31 || g==31 || b==31){c.invalid++;continue;}
                lit=p!=0;
                bright=r>=7 || g>=7 || b>=7;
            }else{
                bright=lit=(p&0xffffffu)!=0;
            }
            c.lit+=lit;c.litInside+=inside && lit;c.brightInside+=inside && bright;
        }
    }
    return c;
}
