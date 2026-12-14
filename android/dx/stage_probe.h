#pragma once
// Diagnostic frames only. Never persist CB contents or guest addresses.
// Fields verified with tools/stage_probe.py on the matching shader hashes.
struct StageSpec { unsigned slot, offset, fields; };
static bool selectStage(const char* key, StageSpec& spec) {
    if(!std::strcmp(key,"002aa93eaa7e2922ffaa18c96d995a1f6eace4f9")){
        spec={0,96,2};return true; // DiskBlurTri, _UVMaxRegion.xy
    }
    if(!std::strcmp(key,"0b19bf76d55522f643cccd776d7c5b280a1da46a")){
        spec={0,144,4};return true; // ComposeSlice, _UVScaleAndMaxRegion
    }
    if(!std::strcmp(key,"3fdccbac3cbb3f5046d8dadea5e1dd5dddb76a5f")){
        spec={0,128,1};return true; // _Intensity
    }
    if(!std::strcmp(key,"397ffb4259ef4a9fcf822103317e4d1988f2a7c1") ||
       !std::strcmp(key,"153f9a0d0fa91970567f3b6cea29adbfb31a167a") ||
       !std::strcmp(key,"ed2aa231aec506f93c96a302cb0adc0b91f44365") ||
       !std::strcmp(key,"f587ed14742485e99733a9fff1b6363d5e78fb6a")){
        spec={1,400,4};return true; // _Color
    }
    return false;
}
static void sampleStageCB(ID3D11DeviceContext *ctx,StageSpec spec,unsigned frame,unsigned target,unsigned draw){
    Ref<ID3D11DeviceContext1> context;
    if(FAILED(ctx->QueryInterface(__uuidof(ID3D11DeviceContext1),reinterpret_cast<void**>(&context.p))) || !context.p)return;
    Ref<ID3D11Buffer> buffer,copy;
    UINT start=0,count=0;
    context.p->PSGetConstantBuffers1(spec.slot,1,&buffer.p,&start,&count);
    D3D11_BUFFER_DESC desc{};
    if(buffer.p)buffer.p->GetDesc(&desc);
    __android_log_print(ANDROID_LOG_INFO,"OriTextures",
        "StageRange frame=%u target=%u draw=%u slot=%u start=%u count=%u bytes=%u",
        frame,target,draw,spec.slot,start,count,desc.ByteWidth);
    unsigned bytes=0,nonzero=0;
    int rgb=-1,alpha=-1;
    unsigned finite=0,positive=0,aboveThreshold=0;
    if(buffer.p && desc.ByteWidth<=65536 && start<desc.ByteWidth/16 && count){
        Ref<ID3D11Device> device;
        ctx->GetDevice(&device.p);
        D3D11_BUFFER_DESC staging{};
        staging.ByteWidth=desc.ByteWidth;
        staging.Usage=D3D11_USAGE_STAGING;
        staging.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        if(device.p && SUCCEEDED(device.p->CreateBuffer(&staging,nullptr,&copy.p)) && copy.p){
            ctx->CopyResource(copy.p,buffer.p);
            D3D11_MAPPED_SUBRESOURCE m{};
            if(SUCCEEDED(ctx->Map(copy.p,0,D3D11_MAP_READ,0,&m))){
                if(m.pData){
                    const auto* data=static_cast<const uint8_t*>(m.pData)+16*start;
                    unsigned left=desc.ByteWidth/16-start;
                    bytes=(left<count?left:count)*16;
                    for(unsigned i=0;i<bytes;i++)nonzero+=data[i]!=0;
                    if(spec.slot==0 && spec.offset==96 && bytes>=120){
                        D3D11_VIEWPORT vp{};UINT n=1;
                        ctx->RSGetViewports(&n,&vp);
                        if(n==1){
                            const float x=vp.Width/1280.f,y=vp.Height/720.f;
                            unsigned bad=0;
                            for(unsigned i=0;i+4<=bytes;i+=4)bad+=!uvFlags(data+i,0.f);
                            __android_log_print(ANDROID_LOG_INFO,"OriTextures",
                                "BlurUV frame=%u target=%u draw=%u maxX=%u maxY=%u scaleX=%u scaleY=%u invalid=%u",
                                frame,target,draw,uvFlags(data+96,x),uvFlags(data+100,y),
                                uvFlags(data+112,x),uvFlags(data+116,y),bad);
                        }
                    }
                    if(spec.fields && spec.offset+spec.fields*4<=bytes){
                        uint32_t v[4]={};
                        std::memcpy(v,data+spec.offset,spec.fields*4);
                        for(unsigned i=0;i<spec.fields;i++){
                            unsigned exponent=(v[i]>>23)&255;
                            if(exponent==255)continue;
                            finite|=1u<<i;
                            if(v[i] && !(v[i]>>31)){
                                positive|=1u<<i;
                                if(exponent>=119)aboveThreshold|=1u<<i;
                            }
                        }
                        rgb=!!((v[0]|v[1]|v[2])&0x7fffffffU);
                        if(spec.fields==4)alpha=!!(v[3]&0x7fffffffU);
                    }
                }
                ctx->Unmap(copy.p,0);
            }
        }
    }
    __android_log_print(ANDROID_LOG_INFO,"OriTextures",
        "StageCB frame=%u target=%u draw=%u slot=%u bytes=%u nonzero=%u rgb=%d alpha=%d finite=%x positive=%x threshold=%x",
        frame,target,draw,spec.slot,bytes,nonzero,rgb,alpha,finite,positive,aboveThreshold);
}
