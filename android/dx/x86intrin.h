#pragma once
// Only the vector primitives used by DXVK Native 1.9.2b.
#include <arm_neon.h>
using __m128i=uint8x16_t;
using __m128=float32x4_t;
inline void _mm_pause(){ __asm__ volatile("yield"); }
inline __m128i _mm_load_si128(const __m128i* p){return vld1q_u8((const uint8_t*)p);}
inline __m128i _mm_cmpeq_epi8(__m128i a,__m128i b){return vceqq_u8(a,b);}
inline __m128i _mm_and_si128(__m128i a,__m128i b){return vandq_u8(a,b);}
inline int _mm_movemask_epi8(__m128i a){
    const uint8x8_t bits={1,2,4,8,16,32,64,128};
    auto v=vandq_u8(vcombine_u8(bits,bits),vreinterpretq_u8_s8(vshrq_n_s8(vreinterpretq_s8_u8(a),7)));
    return vaddv_u8(vget_low_u8(v))|(int(vaddv_u8(vget_high_u8(v)))<<8);
}
inline __m128 _mm_load_ps(const float* a){return vld1q_f32(a);}
inline __m128 _mm_cmpeq_ps(__m128 a,__m128 b){return vreinterpretq_f32_u32(vceqq_f32(a,b));}
inline __m128 _mm_and_ps(__m128 a,__m128 b){return vreinterpretq_f32_u32(vandq_u32(vreinterpretq_u32_f32(a),vreinterpretq_u32_f32(b)));}
inline void _mm_store_ps(float* out,__m128 v){vst1q_f32(out,v);}
