#pragma once
// Unity's unkeyed Win32 checksum calls only (RFC 1321 and RFC 3174).
// This is not a password, signature or authentication implementation.
enum { GH_MD5=0x8003, GH_SHA1=0x8004, GH_CAP=32 };
typedef struct {
    uint64_t handle, provider, bytes;
    uint32_t alg, h[5];
    unsigned char block[64], result[20], done;
} GuestDigest;
static GuestDigest guest_hashes[GH_CAP];
static uint64_t hash_serial;
static uint32_t gh_rot(uint32_t v,unsigned s){return (v<<s)|(v>>(32-s));}
static void gh_compress(GuestDigest *g,const unsigned char *input){
    uint32_t a=g->h[0],b=g->h[1],d=g->h[3],c0=g->h[2],e=g->h[4],w[80];
    unsigned sha=g->alg==GH_SHA1;
    for(unsigned i=0;i<16;i++){
        uint32_t x;
        __builtin_memcpy(&x,input+4*i,4);
        w[i]=sha?__builtin_bswap32(x):x;
    }
    if(sha){
        for(unsigned i=16;i<80;i++)w[i]=gh_rot(w[i-3]^w[i-8]^w[i-14]^w[i-16],1);
        static const uint32_t k[]={0x5a827999,0x6ed9eba1,0x8f1bbcdc,0xca62c1d6};
        for(unsigned i=0;i<80;i++){
            uint32_t f=i<20?((b&c0)|(~b&d)):i>=40 && i<60?((b&c0)|(b&d)|(c0&d)):(b^c0^d);
            uint32_t next=gh_rot(a,5)+f+e+k[i/20]+w[i];
            e=d;d=c0;c0=gh_rot(b,30);b=a;a=next;
        }
        g->h[4]+=e;
    }else{
        static const uint32_t k[64]={
        0xd76aa478u,0xe8c7b756u,0x242070dbu,0xc1bdceeeu,0xf57c0fafu,0x4787c62au,0xa8304613u,0xfd469501u,
        0x698098d8u,0x8b44f7afu,0xffff5bb1u,0x895cd7beu,0x6b901122u,0xfd987193u,0xa679438eu,0x49b40821u,
        0xf61e2562u,0xc040b340u,0x265e5a51u,0xe9b6c7aau,0xd62f105du,0x02441453u,0xd8a1e681u,0xe7d3fbc8u,
        0x21e1cde6u,0xc33707d6u,0xf4d50d87u,0x455a14edu,0xa9e3e905u,0xfcefa3f8u,0x676f02d9u,0x8d2a4c8au,
        0xfffa3942u,0x8771f681u,0x6d9d6122u,0xfde5380cu,0xa4beea44u,0x4bdecfa9u,0xf6bb4b60u,0xbebfbc70u,
        0x289b7ec6u,0xeaa127fau,0xd4ef3085u,0x04881d05u,0xd9d4d039u,0xe6db99e5u,0x1fa27cf8u,0xc4ac5665u,
        0xf4292244u,0x432aff97u,0xab9423a7u,0xfc93a039u,0x655b59c3u,0x8f0ccc92u,0xffeff47du,0x85845dd1u,
        0x6fa87e4fu,0xfe2ce6e0u,0xa3014314u,0x4e0811a1u,0xf7537e82u,0xbd3af235u,0x2ad7d2bbu,0xeb86d391u
        };
        static const unsigned char rot[16]={7,12,17,22,5,9,14,20,4,11,16,23,6,10,15,21};
        for(unsigned i=0;i<64;i++){
            uint32_t f,idx;
            switch(i>>4){
                case 0:f=(b&c0)|(~b&d);idx=i;break;
                case 1:f=(d&b)|(~d&c0);idx=5*i+1;break;
                case 2:f=b^c0^d;idx=3*i+5;break;
                default:f=c0^(b|~d);idx=7*i;break;
            }
            uint32_t next=b+gh_rot(a+f+k[i]+w[idx&15],rot[(i>>4)*4+(i&3)]);
            a=d;d=c0;c0=b;b=next;
        }
    }
    g->h[0]+=a;g->h[1]+=b;g->h[2]+=c0;g->h[3]+=d;
}
static void gh_update(GuestDigest *g,const unsigned char *p,unsigned count){
    while(count){
        unsigned at=g->bytes&63;
        unsigned n=count<64-at?count:64-at;
        memcpy(g->block+at,p,n);
        p+=n;g->bytes+=n;count-=n;
        if(at+n==64)gh_compress(g,g->block);
    }
}
static void gh_finish(GuestDigest *g){
    if(g->done)return;
    unsigned sha=g->alg==GH_SHA1;
    unsigned char tail[72]={0x80};
    unsigned pad=1+((55u-(unsigned)g->bytes)&63);
    uint64_t bits=g->bytes*8;
    if(sha)bits=__builtin_bswap64(bits);
    memcpy(tail+pad,&bits,8);
    gh_update(g,tail,pad+8);
    for(unsigned i=0;i<4+sha;i++){
        uint32_t x=sha?__builtin_bswap32(g->h[i]):g->h[i];
        memcpy(g->result+4*i,&x,4);
    }
    memset(g->block,0,sizeof g->block);
    g->done=1;
}
static GuestDigest *gh_find(uint64_t h){
    GuestDigest *g=&guest_hashes[h&(GH_CAP-1)];
    return h && g->handle==h?g:NULL;
}
static void gh_release(uint64_t provider){
    for(unsigned i=0;i<GH_CAP;i++)if(guest_hashes[i].provider==provider)
        memset(&guest_hashes[i],0,sizeof(GuestDigest));
}
#define GH_FAIL(code) do{guest_local.last_error=(code);RET(0);return;}while(0)
void I_advapi32_dll_CryptCreateHash(CPU *c){
    uint64_t dest=AN(4);
    uint32_t alg=A1;
    if(!dest)GH_FAIL(87);
    wr64(dest,0);
    if(!A0 || rng_handles[A0&(RNG_SLOTS-1)]!=A0)GH_FAIL(6);
    if((uint32_t)A3)GH_FAIL(0x80090009u);
    if(A2 || (alg!=GH_SHA1 && alg!=GH_MD5))GH_FAIL(0x80090008u);
    for(unsigned i=0;i<GH_CAP;i++){
        GuestDigest *g=&guest_hashes[i];
        if(g->handle)continue;
        g->handle=0x4841000000000000ull|((++hash_serial&0x7ffffffffffull)<<5)|i;
        g->provider=A0;g->alg=alg;
        g->h[0]=0x67452301;g->h[1]=0xefcdab89;g->h[2]=0x98badcfe;g->h[3]=0x10325476;
        g->h[4]=0xc3d2e1f0;
        wr64(dest,g->handle);RET(1);return;
    }
    GH_FAIL(8);
}
void I_advapi32_dll_CryptHashData(CPU *c){
    GuestDigest *g=gh_find(A0);
    if(!g)GH_FAIL(0x80090002u);
    if(g->done)GH_FAIL(0x8009000cu);
    if((uint32_t)A3)GH_FAIL(0x80090009u);
    if((uint32_t)A2 && !A1)GH_FAIL(87);
    gh_update(g,PTR(A1),(uint32_t)A2);
    RET(1);
}
void I_advapi32_dll_CryptGetHashParam(CPU *c){
    GuestDigest *g=gh_find(A0);
    if(!g)GH_FAIL(0x80090002u);
    if(!A3)GH_FAIL(87);
    if((uint32_t)AN(4))GH_FAIL(0x80090009u);
    uint32_t kind=A1,length=g->alg==GH_SHA1?20:16;
    if(kind!=1 && kind!=2 && kind!=4)GH_FAIL(0x8009000au);
    unsigned need=kind==2?length:4;
    unsigned cap=A2?rd32(A3):0;
    wr32(A3,need);
    if(!A2){RET(1);return;}
    if(cap<need)GH_FAIL(234);
    if(kind==2){gh_finish(g);memcpy(PTR(A2),g->result,need);}
    else wr32(A2,kind==1?g->alg:length);
    RET(1);
}
void I_advapi32_dll_CryptDestroyHash(CPU *c){
    GuestDigest *g=gh_find(A0);
    if(!g)GH_FAIL(0x80090002u);
    memset(g,0,sizeof *g);
    RET(1);
}
#undef GH_FAIL
