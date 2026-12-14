#pragma once
#include <stdint.h>
// Lengths are bytes for UTF-8 and code units for UTF-16LE. A zero destination
// capacity asks for the required length. Never emit half a surrogate pair.
static int utf_convert(const void *src,int len,void *dst,int cap,int from_wide,int strict) {
    const uint8_t *bytes=src;
    const uint16_t *words=src;
    uint16_t *wide=dst;
    uint8_t *narrow=dst;
    int out=0;
    for(int i=0;i<len;) {
        uint32_t ch;
        if(from_wide) {
            ch=words[i++];
            if(ch>=0xd800 && ch<=0xdfff) {
                if(ch<0xdc00 && i<len && (words[i]&0xfc00)==0xdc00)
                    ch=0x10000+((ch-0xd800)<<10)+(words[i++]&1023);
                else if(strict) return -2;
                else ch=0xfffd;
            }
            int k=ch<0x80?1:ch<0x800?2:ch<0x10000?3:4;
            if(out>INT32_MAX-k || (cap && out+k>cap)) return -1;
            if(cap) {
                for(int j=k-1;j>0;j--) {narrow[out+j]=0x80|(ch&63); ch>>=6;}
                narrow[out]=(k==1?0:k==2?0xc0:k==3?0xe0:0xf0)|ch;
            }
            out+=k;
        } else {
            uint8_t start=bytes[i++];
            int k=start<128?0:start<194?-1:start<224?1:start<240?2:start<245?3:-1;
            ch=k>0?start&(0x7f>>(k+1)):start;
            for(int j=0;j<k;j++) {
                if(i==len || (bytes[i]&0xc0)!=0x80 ||
                    (!j && ((start==224 && bytes[i]<160) || (start==237 && bytes[i]>=160) ||
                            (start==240 && bytes[i]<144) || (start==244 && bytes[i]>=144)))) {
                    k=-1; break;
                }
                ch=(ch<<6)|(bytes[i++]&63);
            }
            if(k<0) { if(strict) return -2; ch=0xfffd; }
            int n=1+(ch>0xffff);
            if(cap && out+n>cap) return -1;
            if(cap && n==1) wide[out]=ch;
            if(cap && n==2) {
                ch-=0x10000;
                wide[out]=0xd800|(ch>>10);
                wide[out+1]=0xdc00|(ch&1023);
            }
            out+=n;
        }
    }
    return out;
}
