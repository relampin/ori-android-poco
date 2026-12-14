#pragma once
#include "hdr_shaders.h"

// Standalone D3D11 control. No guest code, assets, profile or system display.
static int checkHdr(ID3D11Device *dev,ID3D11DeviceContext *ctx,ID3D11RenderTargetView *screen,ID3D11Texture2D *target){
    ID3D11VertexShader *vs=nullptr;
    ID3D11PixelShader *pattern=nullptr,*filter=nullptr;
    CHECK(dev->CreateVertexShader(hdr_makeVertex,sizeof hdr_makeVertex,nullptr,&vs));
    CHECK(dev->CreatePixelShader(hdr_split,sizeof hdr_split,nullptr,&pattern));
    CHECK(dev->CreatePixelShader(hdr_samplePass,sizeof hdr_samplePass,nullptr,&filter));
    D3D11_TEXTURE2D_DESC d{};
    target->GetDesc(&d);
    if(d.Width!=1280 || d.Height!=720 || d.Format!=DXGI_FORMAT_R8G8B8A8_UNORM)return 4;
    d.BindFlags=0;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;d.Usage=D3D11_USAGE_STAGING;d.MiscFlags=0;
    ID3D11Texture2D *cpu=nullptr;
    CHECK(dev->CreateTexture2D(&d,nullptr,&cpu));
    d.BindFlags=D3D11_BIND_RENDER_TARGET|D3D11_BIND_SHADER_RESOURCE;
    d.CPUAccessFlags=0;d.Usage=D3D11_USAGE_DEFAULT;d.Format=DXGI_FORMAT_R11G11B10_FLOAT;
#ifdef CONTROL_RGBA
    d.Format=DXGI_FORMAT_R8G8B8A8_UNORM;
#endif
    ID3D11Texture2D *image[2]={};
    ID3D11ShaderResourceView *input[2]={};
    ID3D11RenderTargetView *output[3]={nullptr,nullptr,screen};
    for(int i=0;i<2;i++){
        CHECK(dev->CreateTexture2D(&d,nullptr,&image[i]));
        CHECK(dev->CreateRenderTargetView(image[i],nullptr,&output[i]));
        CHECK(dev->CreateShaderResourceView(image[i],nullptr,&input[i]));
    }
    float values[64]={};
    values[20]=values[21]=values[22]=values[23]=1;
    D3D11_BUFFER_DESC desc{};
    desc.ByteWidth=sizeof values;desc.BindFlags=D3D11_BIND_CONSTANT_BUFFER;
    D3D11_SUBRESOURCE_DATA data{values,0,0};
    ID3D11Buffer *params=nullptr;
    CHECK(dev->CreateBuffer(&desc,&data,&params));
    D3D11_SAMPLER_DESC sd{};
    sd.Filter=D3D11_FILTER_MIN_MAG_MIP_LINEAR;
#ifdef CONTROL_POINT
    sd.Filter=D3D11_FILTER_MIN_MAG_MIP_POINT;
#endif
    sd.AddressU=sd.AddressV=sd.AddressW=D3D11_TEXTURE_ADDRESS_CLAMP;
    sd.ComparisonFunc=D3D11_COMPARISON_NEVER;sd.MaxAnisotropy=1;sd.MaxLOD=1000;
    ID3D11SamplerState *sampler=nullptr;
    CHECK(dev->CreateSamplerState(&sd,&sampler));
    ctx->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    D3D11_VIEWPORT vp{0,0,1280,720,0,1};
    ctx->RSSetViewports(1,&vp);
    ctx->VSSetShader(vs,nullptr,0);
    ctx->PSSetSamplers(0,1,&sampler);
    ctx->PSSetConstantBuffers(0,1,&params);
    ID3D11Texture2D *separate[2]={};
    ID3D11ShaderResourceView *substitute[2]={};
    for(int i=0;i<3;i++){
#ifdef CONTROL_UNBIND
        ctx->OMSetRenderTargets(0,nullptr,nullptr);
#endif
#ifdef CONTROL_FLUSH
        ctx->OMSetRenderTargets(0,nullptr,nullptr);
        ctx->Flush();
#endif
        ctx->OMSetRenderTargets(1,&output[i],nullptr);
        if(i){
            ID3D11ShaderResourceView *view=input[i-1];
#if defined(CONTROL_COPY) || defined(CONTROL_UPLOAD) || defined(CONTROL_STATIC)
            auto img=d;
            img.BindFlags=D3D11_BIND_SHADER_RESOURCE;
#ifdef CONTROL_COPY
            CHECK(dev->CreateTexture2D(&img,nullptr,&separate[i-1]));
            ctx->CopyResource(separate[i-1],image[i-1]);
#else
            static uint32_t fixture[720][1280];
            for(auto& row:fixture)for(int x=0;x<1280;x++)row[x]=x<640?0x780003c0u:0x001e0000u;
            D3D11_SUBRESOURCE_DATA init{fixture,5120,0};
#ifdef CONTROL_STATIC
            img.BindFlags|=D3D11_BIND_RENDER_TARGET;
#endif
            CHECK(dev->CreateTexture2D(&img,&init,&separate[i-1]));
#endif
            CHECK(dev->CreateShaderResourceView(separate[i-1],nullptr,&substitute[i-1]));
            view=substitute[i-1];
#endif
            ctx->PSSetShaderResources(0,1,&view);
            if(i==2){
                // Transition from a valid texture to an unbound slot, then back.
                ID3D11ShaderResourceView *none=nullptr;
                ctx->PSSetShaderResources(0,1,&none);
                const float initial[4]={1,1,1,1};
                ctx->ClearRenderTargetView(screen,initial);
                ctx->Draw(3,0);
                ctx->CopyResource(cpu,target);
                D3D11_MAPPED_SUBRESOURCE check{};
                CHECK(ctx->Map(cpu,0,D3D11_MAP_READ,0,&check));
                unsigned black=0;
                for(unsigned y=0;y<720;y++)for(unsigned x=0;x<1280;x++){
                    uint32_t p;
                    memcpy(&p,static_cast<const uint8_t*>(check.pData)+y*check.RowPitch+4*x,4);
                    black+=p==0xff000000u;
                }
                ctx->Unmap(cpu,0);
                printf("Unbound slot: %u/921600 black\n",black);
                if(black!=921600)return 7;
                ctx->PSSetShaderResources(0,1,&view);
            }
            ID3D11ShaderResourceView *bound=nullptr;
            ctx->PSGetShaderResources(0,1,&bound);
            printf("Pass %d view bound: %d\n",i,int(view==bound));
            if(bound)bound->Release();
        }
        ctx->PSSetShader(i?filter:pattern,nullptr,0);
        ctx->Draw(3,0);
    }
    ctx->ClearState();
    ctx->CopyResource(cpu,target);
    D3D11_MAPPED_SUBRESOURCE map{};
    CHECK(ctx->Map(cpu,0,D3D11_MAP_READ,0,&map));
    unsigned correct=0,lit=0;
    for(unsigned y=0;y<720;y++)for(unsigned x=0;x<1280;x++){
        uint32_t p;
        memcpy(&p,static_cast<const uint8_t*>(map.pData)+y*map.RowPitch+4*x,4);
        correct+=p==(x<640?0xffff00ffu:0xff00ff00u);
        lit+=!!(p&0xffffff);
        if(y==360 && (x==100 || x==1100))printf("control RGBA x=%u pixel=%08x\n",x,p);
    }
    ctx->Unmap(cpu,0);
    printf("HDR chain: %u/921600, RGB lit %u\n",correct,lit);
    ID3D11Texture2D *readback=nullptr;
    d.BindFlags=0;d.Usage=D3D11_USAGE_STAGING;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
    CHECK(dev->CreateTexture2D(&d,nullptr,&readback));
    for(int i=0;i<2;i++){
        ctx->CopyResource(readback,image[i]);
        CHECK(ctx->Map(readback,0,D3D11_MAP_READ,0,&map));
        unsigned active=0;
        for(unsigned y=0;y<720;y++)for(unsigned x=0;x<1280;x++){
            uint32_t p;
            memcpy(&p,static_cast<const uint8_t*>(map.pData)+y*map.RowPitch+4*x,4);
            active+=(d.Format==DXGI_FORMAT_R11G11B10_FLOAT?p:(p&0xffffffu))!=0;
            if(y==360 && (x==100 || x==1100))printf("control format=%d pass=%d x=%u pixel=%08x\n",d.Format,i,x,p);
        }
        printf("control format=%d pass=%d active=%u\n",d.Format,i,active);
        ctx->Unmap(readback,0);
    }
    readback->Release();
    for(int i=0;i<2;i++){if(substitute[i])substitute[i]->Release();if(separate[i])separate[i]->Release();}
    for(int i=0;i<2;i++){output[i]->Release();input[i]->Release();image[i]->Release();}
    params->Release();sampler->Release();vs->Release();pattern->Release();filter->Release();cpu->Release();
    return correct==921600?0:5;
}
