#pragma once
// 0 means unchanged. Otherwise return the D3D source slot plus one.
static inline unsigned probeSource(bool enabled,unsigned frame,bool blur,bool post){
    if(!enabled || blur==post)return 0;
    if(blur && (frame==4200 || frame==5500))return 1;
    return post && frame==5500 ? 2 : 0;
}
// Bit 0 finite, 1 positive, 2 in (0,1], 3 near the viewport ratio.
static inline unsigned uvFlags(const uint8_t *data,float ratio){
    float value;
    __builtin_memcpy(&value,data,sizeof value);
    if(!__builtin_isfinite(value))return 0;
    if(value<=0)return 1;
    return 3u | (value<=1 ? 4u:0u) | (__builtin_fabsf(value-ratio)<=0.003f ? 8u:0u);
}
