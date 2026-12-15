// Inspect the DXVK shader actually bound at the time of a draw.
// Keep only shader IDs, binding metadata and aggregate flags, never raw constant values.
#include "d3d11/d3d11_shader.h"
#include "dxbc/dxbc_util.h"
#include "dxvk/dxvk_pipelayout.h"
#include <android/log.h>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include "blur_probe.h"

namespace {
struct FrameIds {
    unsigned frame=0,n=0;
    uintptr_t ids[512]={};
    unsigned id(ID3D11Resource *r) {
        if(!r)return 0;
        auto key=reinterpret_cast<uintptr_t>(r);
        for(unsigned i=0;i<n;i++)if(ids[i]==key)return i+1;
        if(n>=512)return 0;
        ids[n++]=key;
        return n;
    }
};
thread_local FrameIds ids;
template<typename T> struct Ref {
    T* p=nullptr;
    ~Ref(){if(p)p->Release();}
};
#include "stage_probe.h"
}


extern "C" void oriActorKeys(ID3D11DeviceContext *ctx,unsigned *vs,unsigned *ps) noexcept {
    try {
        Ref<ID3D11PixelShader> pixel;
        Ref<ID3D11VertexShader> vertex;
        ctx->PSGetShader(&pixel.p,nullptr,nullptr);
        ctx->VSGetShader(&vertex.p,nullptr,nullptr);
        auto p=dynamic_cast<dxvk::D3D11PixelShader*>(pixel.p);
        auto v=dynamic_cast<dxvk::D3D11VertexShader*>(vertex.p);
        if(p && p->GetCommonShader()->GetShader()!=nullptr)
            *ps=p->GetCommonShader()->GetShader()->getShaderKey().sha1().dword(0);
        if(v && v->GetCommonShader()->GetShader()!=nullptr)
            *vs=v->GetCommonShader()->GetShader()->getShaderKey().sha1().dword(0);
    } catch(...) {}
}

extern "C" unsigned oriInspectPixelShader(ID3D11DeviceContext *ctx, ID3D11Texture2D *dest,
                                     unsigned frame,unsigned target,unsigned draw) noexcept {
    try{
        Ref<ID3D11PixelShader> ps;
        ctx->PSGetShader(&ps.p,nullptr,nullptr);
        auto native=dynamic_cast<dxvk::D3D11PixelShader*>(ps.p);
        if(!native)return 0;
        auto shader=native->GetCommonShader()->GetShader();
        if(shader==nullptr)return 0;
        std::string key=shader->debugName();
        if(key.size()!=43 || key.compare(0,3,"FS_") ||
            std::strspn(key.c_str()+3,"0123456789abcdef")!=40)return 0;
        dxvk::DxvkDescriptorSlotMapping slots;
        shader->defineResourceSlots(slots);
        auto stage=dxvk::DxbcProgramType::PixelShader;
        const auto base=dxvk::computeSrvBinding(stage,0);
        const auto buffers=dxvk::computeConstantBufferBinding(stage,0);
        const auto samplers=dxvk::computeSamplerBinding(stage,0);
        uint32_t declared=0,bound=0,cb=0,samplerMask=0;
        for(unsigned i=0;i<slots.bindingCount();++i){
            auto slot=slots.bindingInfos()[i].slot;
            if(slot>=samplers && slot-samplers<16)samplerMask|=1u<<(slot-samplers);
            if(slot>=base && slot-base<32)declared |= 1u<<(slot-base);
            if(slot>=buffers && slot-buffers<14)cb |= 1u<<(slot-buffers);
        }
        if(frame!=ids.frame){ids=FrameIds{};ids.frame=frame;}
        unsigned out=ids.id(dest);
        char sources[320]={};
        unsigned pos=0;
        for(unsigned i=0;i<32;i++){
            Ref<ID3D11ShaderResourceView> srv;
            ctx->PSGetShaderResources(i,1,&srv.p);
            if(!srv.p)continue;
            bound|=1u<<i;
            if(!(declared&(1u<<i)))continue;
            Ref<ID3D11Resource> resource;
            srv.p->GetResource(&resource.p);
            const int count=std::snprintf(sources+pos,sizeof(sources)-pos,"%u=%u,",i,ids.id(resource.p));
            if(count<0 || unsigned(count)>=sizeof(sources)-pos)break;
            pos+=unsigned(count);
        }
        __android_log_print(ANDROID_LOG_INFO,"OriTextures",
            "ScenePS frame=%u target=%u draw=%u digest=%s declared=%x bound=%x cb=%x dest=%u sources=%s",
            frame,target,draw,key.c_str()+3,declared,bound,cb,out,sources);
        StageSpec spec{};
        if(frame>=3800 && selectStage(key.c_str()+3,spec)){
            unsigned boundSamplers=0,point=0,linear=0,clamp=0;
            for(unsigned i=0;i<16;i++){
                if(!(samplerMask&(1u<<i)))continue;
                Ref<ID3D11SamplerState> state;
                ctx->PSGetSamplers(i,1,&state.p);
                if(!state.p)continue;
                boundSamplers|=1u<<i;
                D3D11_SAMPLER_DESC d{};
                state.p->GetDesc(&d);
                if(d.Filter==D3D11_FILTER_MIN_MAG_MIP_POINT)point|=1u<<i;
                if((unsigned(d.Filter)&0x14u)==0x14u)linear|=1u<<i;
                if(d.AddressU==D3D11_TEXTURE_ADDRESS_CLAMP && d.AddressV==D3D11_TEXTURE_ADDRESS_CLAMP)clamp|=1u<<i;
            }
            __android_log_print(ANDROID_LOG_INFO,"OriTextures",
                "StageSamplers frame=%u target=%u draw=%u declared=%x active=%x point=%x linear=%x clamp=%x",
                frame,target,draw,samplerMask,boundSamplers,point,linear,clamp);
            if(cb&(1u<<spec.slot))sampleStageCB(ctx,spec,frame,target,draw);
            const unsigned experiment=probeSource(std::getenv("ORI_BLUR_PROBE")!=nullptr,frame,
                !std::strcmp(key.c_str()+3,"002aa93eaa7e2922ffaa18c96d995a1f6eace4f9"),
                !std::strcmp(key.c_str()+3,"3fdccbac3cbb3f5046d8dadea5e1dd5dddb76a5f"));
            return 0x80000000u | (experiment<<16) | (declared&bound&0xfffu);
        }
    }catch(...){
        __android_log_print(ANDROID_LOG_INFO,"OriTextures","ScenePS unavailable frame=%u",frame);
    }
    return 0;
}
