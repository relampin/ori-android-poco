// Exercise real D3D11 -> Vulkan render target and a CPU staging readback.
#include <cstdint>
#include <cstring>
#ifdef CHECK_SURFACE
#include "probe_surface.h"
#endif
#include <d3d11.h>
extern "C" uint32_t native_dx(unsigned,unsigned,void*,const uint64_t*,void**);
#include <cstdio>
#include <cstdint>
#include <cstring>
#define CHECK(op) do { HRESULT h=(op); if(FAILED(h)) {printf("error %s %#x\n",#op,(unsigned)h); return 1;} } while(0)
#ifdef CHECK_HDR
#include "hdr_check.h"
#ifdef CHECK_STREAM
#include "stream_check.h"
#endif
#endif
int main() {
    setbuf(stdout,nullptr);
    ID3D11Device* dev=nullptr;
    ID3D11DeviceContext* ctx=nullptr;
    D3D_FEATURE_LEVEL requested[]={D3D_FEATURE_LEVEL_11_0,D3D_FEATURE_LEVEL_10_1,D3D_FEATURE_LEVEL_10_0};
    D3D_FEATURE_LEVEL level={};
#ifdef CHECK_HDR
    // Ask the same ARM64 entry point as the player to select the mobile feature set.
    uint64_t creation[]={0,D3D_DRIVER_TYPE_HARDWARE,0,0,(uintptr_t)requested,3,D3D11_SDK_VERSION,0,(uintptr_t)&level,0};
    void *created[2]={};
    CHECK(native_dx(0,0,nullptr,creation,created));
    dev=static_cast<ID3D11Device*>(created[0]);
    ctx=static_cast<ID3D11DeviceContext*>(created[1]);
#else
    CHECK(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,requested,3,D3D11_SDK_VERSION,&dev,&level,&ctx));
#endif
    printf("Device %x\n",unsigned(level));
    D3D11_TEXTURE2D_DESC desc={};
    desc.Width=64; desc.Height=32; desc.ArraySize=desc.MipLevels=desc.SampleDesc.Count=1;
    desc.Format=DXGI_FORMAT_R8G8B8A8_UNORM;
    desc.BindFlags=D3D11_BIND_RENDER_TARGET;
    ID3D11Texture2D *tex=nullptr,*cpu=nullptr;
    ID3D11RenderTargetView* rtv=nullptr;
    CHECK(dev->CreateTexture2D(&desc,nullptr,&tex));
    CHECK(dev->CreateRenderTargetView(tex,nullptr,&rtv));
    desc.Usage=D3D11_USAGE_STAGING; desc.BindFlags=0; desc.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
    CHECK(dev->CreateTexture2D(&desc,nullptr,&cpu));
    for(unsigned k=0;k<3;k++) {
        float rgba[4]={0,0,0,1}; rgba[k]=1;
        ctx->ClearRenderTargetView(rtv,rgba); ctx->CopyResource(cpu,tex);
        D3D11_MAPPED_SUBRESOURCE map={};
        CHECK(ctx->Map(cpu,0,D3D11_MAP_READ,0,&map));
        uint32_t expected=0xff000000u|(255u<<(8*k));
        unsigned count=0;
        for(unsigned y=0;y<32;y++) for(unsigned x=0;x<64;x++){
            uint32_t val;
            memcpy(&val,static_cast<uint8_t*>(map.pData)+map.RowPitch*y+4*x,4);
            count+=val==expected;
        }
        ctx->Unmap(cpu,0);
        printf("RGBA%u: %u/2048\n",k,count);
        if(count!=2048) return 2;
    }
#ifdef CHECK_STREAM
    D3D11_VIEWPORT viewport{0,0,64,32,0,1};
    ctx->RSSetViewports(1,&viewport);
    ctx->OMSetRenderTargets(1,&rtv,nullptr);
    if(int rc=checkStream(dev,ctx))return rc;
    ctx->OMSetRenderTargets(0,nullptr,nullptr);
#endif
    cpu->Release(); rtv->Release(); tex->Release();
#ifdef CHECK_SURFACE
    IDXGIFactory1 *factory=nullptr;
    CHECK(CreateDXGIFactory1(__uuidof(IDXGIFactory1),reinterpret_cast<void**>(&factory)));
    DXGI_SWAP_CHAIN_DESC sd{};
#ifdef CHECK_HDR
    sd.BufferDesc.Width=1280;sd.BufferDesc.Height=720;
#else
    sd.BufferDesc.Width=64; sd.BufferDesc.Height=32;
#endif
    sd.BufferDesc.Format=DXGI_FORMAT_R8G8B8A8_UNORM;
    sd.SampleDesc.Count=1;
    sd.BufferUsage=DXGI_USAGE_RENDER_TARGET_OUTPUT;
    sd.BufferCount=2; sd.Windowed=TRUE; sd.SwapEffect=DXGI_SWAP_EFFECT_DISCARD;
    uint64_t args[]={0,(uintptr_t)dev,(uintptr_t)&sd,0,(uintptr_t)guest_surface(sd.BufferDesc.Width,sd.BufferDesc.Height)};
    void *out[2]{};
    CHECK(native_dx(1,10,factory,args,out));
    auto sc=static_cast<IDXGISwapChain*>(out[0]);
    auto id=__uuidof(ID3D11Texture2D);
    args[1]=0;args[2]=(uintptr_t)&id;
    CHECK(native_dx(10,9,sc,args,out));
    tex=static_cast<ID3D11Texture2D*>(out[0]);
    CHECK(dev->CreateRenderTargetView(tex,nullptr,&rtv));
#ifdef CHECK_HDR
    if(int rc=checkHdr(dev,ctx,rtv,tex))return rc;
#else
    float color[]={1,0,1,1};
    ctx->ClearRenderTargetView(rtv,color);
#endif
    args[1]=1;args[2]=0;
    CHECK(native_dx(10,8,sc,args,out));
    for(int i=0;i<150 && !__atomic_load_n(&frame_count,__ATOMIC_ACQUIRE);i++) usleep(20000);
    unsigned pixel=__atomic_load_n(&frame_pixel,__ATOMIC_ACQUIRE);
    printf("Swapchain through Android queue: %#x\n",pixel);
    rtv->Release();tex->Release();sc->Release();factory->Release();
    ctx->Release();dev->Release();
    close_queue();
    if(pixel!=0xffff00ffu) return 3;
#ifdef CHECK_HDR
    printf("Varied Android frames: %u\n",frames_varied);
    if(!frames_varied)return 6;
#endif
#else
    ctx->Release();dev->Release();
#endif
    puts("D3D11 readback passed");
    return 0;
}
