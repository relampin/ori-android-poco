#pragma once
// Optional reduced readback of rendered scene surfaces. No sampled shader inputs,
// game files, display chrome or other apps are accessed.
#include <zlib.h>
#include <fcntl.h>
#include <unistd.h>
#include <cmath>
#include <memory>
namespace ori_probe {
static float uf(unsigned code,unsigned m){
    unsigned exp=code>>m;
    unsigned mant=code&((1u<<m)-1u);
    if(exp==31)return -1.f;
    if(!exp)return std::ldexp(float(mant),-14-int(m));
    return std::ldexp(float((1u<<m)+mant),int(exp)-15-int(m));
}
static void be32(unsigned char* o,unsigned x){
    o[0]=x>>24;o[1]=x>>16;o[2]=x>>8;o[3]=x;
}
static bool chunk(FILE* f,const char* tag,const unsigned char* p,unsigned n){
    unsigned char temp[4];
    be32(temp,n);
    uLong check=crc32(0,reinterpret_cast<const Bytef*>(tag),4);
    if(n)check=crc32(check,p,n);
    if(fwrite(temp,1,4,f)!=4 || fwrite(tag,1,4,f)!=4 || (n && fwrite(p,1,n,f)!=n))return false;
    be32(temp,check);
    return fwrite(temp,1,4,f)==4;
}
static void stage(const uint8_t* src,unsigned pitch,unsigned format,unsigned frame,unsigned view){
    const char* root=std::getenv("ORI_TARGET_DIR");
    if(!root || *root!='/' || pitch<5120 || frame!=7000)return;
    static unsigned images;
    if(images>=16)return;
    constexpr unsigned w=320,h=180,bytes=(3*w+1)*h;
    std::unique_ptr<unsigned char[]> raw(new(std::nothrow) unsigned char[bytes]);
    if(!raw)return;
    unsigned invalid=0,valid=0;
    float maxv=0.f;
    for(unsigned y=0;y<h;y++){
        auto out=raw.get()+y*(3*w+1);
        *out++=0;
        const uint8_t* line=src+(4*y+2)*pitch;
        for(unsigned x=0;x<w;x++){
            uint32_t v;
            std::memcpy(&v,line+(4*x+2)*4,4);
            if(format==26){
                float rgb[]={uf(v&2047,6),uf((v>>11)&2047,6),uf(v>>22,5)};
                for(float t:rgb){
                    if(t<0){invalid++;t=0.f;}
                    if(t>maxv)maxv=t;
                    valid+=t>0.f;
                    *out++=uint8_t(std::sqrt(t/(1.f+t))*255.f+.5f);
                }
            }else{
                for(int k=0;k<3;k++){*out++=uint8_t(v>>(8*k));valid+=out[-1]!=0;}
            }
        }
    }
    __android_log_print(ANDROID_LOG_INFO,"OriTextures","SceneProbe frame=%u target=%u fmt=%u channels=%u invalid=%u max=%g",frame,view,format,valid,invalid,maxv);
    if(!valid)return;
    uLongf n=compressBound(bytes);
    std::unique_ptr<unsigned char[]> buf(new(std::nothrow) unsigned char[n]);
    if(!buf || compress2(buf.get(),&n,raw.get(),bytes,Z_BEST_SPEED)!=Z_OK)return;
    char path[512];
    int len=std::snprintf(path,sizeof path,"%s/ori-pass-%u-%u-%u.png",root,unsigned(getpid()),frame,view);
    if(len<1 || len>=int(sizeof path))return;
    int fd=open(path,O_CREAT|O_WRONLY|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0640);
    if(fd<0)return;
    FILE* f=fdopen(fd,"wb");
    if(!f){close(fd);return;}
    uint8_t header[13]={0,0,0,0,0,0,0,0,8,2,0,0,0};
    be32(header,w);be32(header+4,h);
    const unsigned char sig[]={137,80,78,71,13,10,26,10};
    bool ok=fwrite(sig,1,8,f)==8 && chunk(f,"IHDR",header,sizeof header)
        && chunk(f,"IDAT",buf.get(),unsigned(n)) && chunk(f,"IEND",nullptr,0);
    if(!fclose(f) && ok)images++;
}
}
