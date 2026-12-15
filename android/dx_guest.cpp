// DXVK Native uses Android wchar_t. Convert DXGI descriptors to Win64 UTF-16.
#include <d3d11.h>
#include <dxgi1_3.h>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <cstdio>
#include <time.h>
#include <android/log.h>
#include <d3d11_4.h>
#include <dxgi1_4.h>
#include "dx_forward.inc"
#include "render_probe.h"
#include "full_color.h"
extern std::mutex dxCreationLock;
extern "C" unsigned oriInspectPixelShader(ID3D11DeviceContext*,ID3D11Texture2D*,unsigned,unsigned,unsigned) noexcept;
extern "C" void oriPipelineStats(unsigned *) __attribute__((weak));

namespace {
template<class T> struct FrameRef {
    T *p=nullptr;
    ~FrameRef(){if(p)p->Release();}
};
static bool passInputEnabled();
// Compare pre-Present RGB with PixelCopy downstream, without retaining pixel data.
static HRESULT inspectTexture(ID3D11Texture2D *texture,unsigned frame,const char *stage,unsigned view=0) {
    FrameRef<ID3D11Texture2D> copy;
    FrameRef<ID3D11Device> dev;
    FrameRef<ID3D11DeviceContext> ctx;
    HRESULT hr;
    D3D11_TEXTURE2D_DESC d{};
    texture->GetDesc(&d);
    const bool sampledInput=*stage=='S';
    if(d.SampleDesc.Count!=1 || d.ArraySize!=1 || (!sampledInput && d.MipLevels!=1) || !d.Width || !d.Height ||
        uint64_t(d.Width)*d.Height>4096*2160)return E_NOTIMPL;
    unsigned mask=0xffffff,step=4;
    if(!sampledInput && *stage!='P' && (d.Width<256 || d.Height<144 || d.Width>2048 || d.Height>1440))return S_FALSE;
    switch(d.Format){
        case DXGI_FORMAT_R16G16B16A16_FLOAT: case DXGI_FORMAT_R16G16B16A16_TYPELESS:
            step=8;break;
        case DXGI_FORMAT_R11G11B10_FLOAT:mask=0xffffffffu;break;
        case DXGI_FORMAT_R8G8B8A8_TYPELESS: case DXGI_FORMAT_B8G8R8A8_TYPELESS:
        case DXGI_FORMAT_B8G8R8A8_UNORM: case DXGI_FORMAT_B8G8R8A8_UNORM_SRGB:
        case DXGI_FORMAT_B8G8R8X8_UNORM: case DXGI_FORMAT_B8G8R8X8_UNORM_SRGB:
        case DXGI_FORMAT_R8G8B8A8_UNORM: case DXGI_FORMAT_R8G8B8A8_UNORM_SRGB:break;
        case DXGI_FORMAT_R10G10B10A2_UNORM:mask=0x3fffffff;break;
        default:return E_NOTIMPL;
    }
    texture->GetDevice(&dev.p);
    if(!dev.p)return E_FAIL;
    dev.p->GetImmediateContext(&ctx.p);
    if(!ctx.p)return E_FAIL;
    d.MipLevels=1;
    d.Usage=D3D11_USAGE_STAGING;
    d.BindFlags=0;d.MiscFlags=0;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
    hr=dev.p->CreateTexture2D(&d,nullptr,&copy.p);
    if(FAILED(hr) || !copy.p)return FAILED(hr)?hr:E_FAIL;
    if(sampledInput)ctx.p->CopySubresourceRegion(copy.p,0,0,0,0,texture,0,nullptr);
    else ctx.p->CopyResource(copy.p,texture);
    D3D11_MAPPED_SUBRESOURCE m{};
    hr=ctx.p->Map(copy.p,0,D3D11_MAP_READ,0,&m);
    if(FAILED(hr))return hr;
    D3D11_VIEWPORT vp{};UINT nv=1;
    bool focused=!std::strncmp(stage,"Stage",5);
    bool output=(!std::strncmp(stage,"StageBefore ",12) || !std::strncmp(stage,"StageAfter ",11) || !std::strncmp(stage,"StageRelay ",11)
                 || !std::strcmp(stage,"FinalOutput") || (!std::strcmp(stage,"PrePresent") && (frame==4200 || frame==5500 || frame==6000)));
    if(focused || output)ctx.p->RSGetViewports(&nv,&vp);
    unsigned lit=0,alpha=0,different=0,first=0,inside=0,insideLit=0,invalid=0;
    if(m.pData && m.RowPitch>=step*d.Width){
        for(unsigned y=0;y<72;y++){
            const auto *row=static_cast<const uint8_t*>(m.pData)+m.RowPitch*((y*2+1)*d.Height/144);
            for(unsigned x=0;x<128;x++){
                uint32_t pixel;
                const auto *src=row+step*((x*2+1)*d.Width/256);
                if(step==8){
                    uint16_t half[4];std::memcpy(half,src,8);
                    pixel=(half[0]>>8)|((half[1]>>8)<<8)|((half[2]>>8)<<16)|(uint32_t(half[3]>>8)<<24);
                }else std::memcpy(&pixel,src,4);
                if(!x && !y)first=pixel&mask;
                if(focused && nv){
                    float px=float((x*2+1)*d.Width/256)+0.5f,py=float((y*2+1)*d.Height/144)+0.5f;
                    bool in=px>=vp.TopLeftX && px<vp.TopLeftX+vp.Width && py>=vp.TopLeftY && py<vp.TopLeftY+vp.Height;
                    bool finite=d.Format!=DXGI_FORMAT_R11G11B10_FLOAT ||
                        (((pixel>>6)&31)!=31 && ((pixel>>17)&31)!=31 && ((pixel>>27)&31)!=31);
                    invalid+=!finite;
                    inside+=in;
                    insideLit+=in && finite && (pixel&mask);
                }
                lit+=!!(pixel&mask);
                different+=(pixel&mask)!=first;
                alpha+=!!(pixel&~mask);
            }
        }
        if(output && passInputEnabled()){
            PixelCount c=fullColor(static_cast<const uint8_t*>(m.pData),m.RowPitch,d.Width,d.Height,unsigned(d.Format),
                vp.TopLeftX,vp.TopLeftY,vp.Width,vp.Height);
            __android_log_print(ANDROID_LOG_INFO,"OriTextures",
                "FullRGB frame=%u phase=%s pixels=%u lit=%u inside=%u litInside=%u brightInside=%u invalid=%u",
                frame,stage,c.pixels,c.lit,c.inside,c.litInside,c.brightInside,c.invalid);
        }
        if(view && different && frame==7000 && d.Width==1280 && d.Height==720 && (d.Format==26 || d.Format==27 || d.Format==28))
            ori_probe::stage(static_cast<const uint8_t*>(m.pData),m.RowPitch,d.Format,frame,view);
    }else hr=E_FAIL;
    ctx.p->Unmap(copy.p,0);
    if(focused && nv && SUCCEEDED(hr))__android_log_print(ANDROID_LOG_INFO,"OriTextures",
        "Region %s frame=%u viewport=%.0f,%.0f,%.0f,%.0f inside=%u litIn=%u invalid11=%u",
        stage,frame,vp.TopLeftX,vp.TopLeftY,vp.Width,vp.Height,inside,insideLit,invalid);
    if(SUCCEEDED(hr))__android_log_print(ANDROID_LOG_INFO,"OriTextures",
        "%s frame=%u size=%ux%u fmt=%u lit=%u different=%u alpha=%u samples=9216",
        stage,frame,d.Width,d.Height,d.Format,lit,different,alpha);
    return hr;
}
struct PassStats {
    unsigned frame=1,draws=0,passDraws=0,changes=0,clears=0,copies=0,samples=0;
    unsigned targets=0,screenDraws=0,offscreenDraws=0,emptyViewport=0,missingShader=0,maskedOut=0;
    uintptr_t screenId=0;
    bool probeFrame()const{return frame==3400 || frame==3800 || frame==4200 || frame==5500 || frame==6000;}
    bool detailed()const{return (probeFrame() && passInputEnabled()) || frame==5500 || frame==5900 || frame==6000 || frame==7000 || frame==9000;}
    bool enabled()const{
        if(detailed())return true;
        return frame==1000 || frame==4200 || frame==4450 || frame==4600 || frame==4900 ||
            frame==5300 || frame==6000 || frame==7000 || frame==8000;
    }
};
static thread_local PassStats pass;

// A complete interval runs from the previous successful Present's return to
// this one's return. CPU time covers only the thread submitting the frame.
struct PresentStamp {
    uint64_t wall=0,cpu=0;
    constexpr bool follows(PresentStamp prior)const {
        return prior.wall && wall>=prior.wall && cpu>=prior.cpu;
    }
};
static PresentStamp presentStamp(){
    timespec wall{},cpu{};
    if(clock_gettime(CLOCK_MONOTONIC,&wall) || clock_gettime(CLOCK_THREAD_CPUTIME_ID,&cpu))return {};
    return {uint64_t(wall.tv_sec)*1000000000+wall.tv_nsec,uint64_t(cpu.tv_sec)*1000000000+cpu.tv_nsec};
}
struct PresentTiming {
    PresentStamp previous{};
    unsigned frame=0,samples=0,syncMin=0,syncMax=0;
    uint64_t present=0,presentCpu=0,outside=0,outsideCpu=0;

    constexpr bool record(PresentStamp start,PresentStamp end,unsigned sync,bool success){
        if(!success){previous={};return false;}
        if(frame%120==0){
            samples=0;
            present=presentCpu=outside=outsideCpu=0;
        }
        if(start.follows(previous) && end.follows(start)){
            if(!samples || sync<syncMin)syncMin=sync;
            if(!samples || sync>syncMax)syncMax=sync;
            present+=end.wall-start.wall;
            presentCpu+=end.cpu-start.cpu;
            outside+=start.wall-previous.wall;
            outsideCpu+=start.cpu-previous.cpu;
            samples++;
        }
        previous=end;
        return ++frame%120==0 && samples!=0;
    }
    constexpr unsigned meanUs(uint64_t ns)const {
        return samples?unsigned((ns/samples+500)/1000):0;
    }
};
static thread_local PresentTiming timing;
// Capture state immediately before a sampled draw, while shader inputs are
// still bound. Record aggregate RGB values only. Never substitute an input
// for the actual screen or issue a second draw.
static thread_local unsigned activeGuestQueries;
#include "pass_inputs.h"
#include "actor_probe.h"
static thread_local unsigned discardCalls,retainedViews;
static bool finalTarget(ID3D11DeviceContext *ctx,FrameRef<ID3D11Texture2D>& image){
    if(!pass.screenId || ctx->GetType()!=D3D11_DEVICE_CONTEXT_IMMEDIATE)return false;
    FrameRef<ID3D11RenderTargetView> view;
    FrameRef<ID3D11Resource> resource;
    ctx->OMGetRenderTargets(1,&view.p,nullptr);
    if(!view.p)return false;
    view.p->GetResource(&resource.p);
    if(!resource.p || FAILED(resource.p->QueryInterface(__uuidof(ID3D11Texture2D),reinterpret_cast<void**>(&image.p))))return false;
    return image.p && reinterpret_cast<uintptr_t>(image.p)==pass.screenId;
}
static uint32_t finalDraw(ID3D11DeviceContext *ctx,ID3D11Texture2D *target,
                          unsigned kind,unsigned slot,void *native,const uint64_t *a){
    FrameRef<ID3D11Predicate> predicate;
    bool hasQuery=false;
    try{
        FrameRef<ID3D11RasterizerState> rs;
        FrameRef<ID3D11DepthStencilState> ds;
        FrameRef<ID3D11DepthStencilView> z;
        FrameRef<ID3D11BlendState> bs;
        UINT ref=0;
        ctx->RSGetState(&rs.p);ctx->OMGetDepthStencilState(&ds.p,&ref);
        ctx->OMGetRenderTargets(0,nullptr,&z.p);
        ctx->OMGetBlendState(&bs.p,nullptr,nullptr);
        D3D11_RASTERIZER_DESC rd{};rd.CullMode=D3D11_CULL_BACK;
        D3D11_DEPTH_STENCIL_DESC zd{};zd.DepthEnable=TRUE;
        D3D11_BLEND_DESC bd{};
        if(rs.p)rs.p->GetDesc(&rd);
        if(ds.p)ds.p->GetDesc(&zd);
        if(bs.p)bs.p->GetDesc(&bd);
        D3D11_RECT rect{};UINT nr=1;
        ctx->RSGetScissorRects(&nr,&rect);
        D3D11_PRIMITIVE_TOPOLOGY topology{};
        ctx->IAGetPrimitiveTopology(&topology);
        __android_log_print(ANDROID_LOG_INFO,"OriTextures",
            "FinalDraw frame=%u slot=%u count=%u topology=%u cull=%u ccw=%d depth=%d stencil=%d blend=%d scissor=%d,%d,%d,%d,%d",
            pass.frame,slot,slot<=21?unsigned(a[1]):0,unsigned(topology),unsigned(rd.CullMode),int(rd.FrontCounterClockwise),
            int(z.p && zd.DepthEnable),int(z.p && zd.StencilEnable),int(bd.RenderTarget[0].BlendEnable),int(rd.ScissorEnable),
            int(rect.left),int(rect.top),int(rect.right),int(rect.bottom));
        for(unsigned i=0;i<16;i++){
            FrameRef<ID3D11ShaderResourceView> srv;
            FrameRef<ID3D11Resource> res;
            FrameRef<ID3D11Texture2D> tex;
            ctx->PSGetShaderResources(i,1,&srv.p);
            if(!srv.p)continue;
            srv.p->GetResource(&res.p);
            if(!res.p || FAILED(res.p->QueryInterface(__uuidof(ID3D11Texture2D),reinterpret_cast<void**>(&tex.p))) || !tex.p)continue;
            D3D11_TEXTURE2D_DESC d{};tex.p->GetDesc(&d);
            char tag[48];
            std::snprintf(tag,sizeof tag,"FinalInput slot=%u",i);
            HRESULT hr=inspectTexture(tex.p,pass.frame,tag);
            if(hr!=S_OK)__android_log_print(ANDROID_LOG_INFO,"OriTextures","FinalInput slot=%u frame=%u size=%ux%u fmt=%u mips=%u skipped=%x",
                i,pass.frame,d.Width,d.Height,d.Format,d.MipLevels,unsigned(hr));
        }
        FrameRef<ID3D11Device> device;
        ctx->GetDevice(&device.p);
        D3D11_QUERY_DESC desc{D3D11_QUERY_OCCLUSION_PREDICATE,0};
        if(!activeGuestQueries && device.p && SUCCEEDED(device.p->CreatePredicate(&desc,&predicate.p)) && predicate.p){
            ctx->Begin(predicate.p);hasQuery=true;
        }
    }catch(...){__android_log_print(ANDROID_LOG_INFO,"OriTextures","Draw state unavailable frame=%u",pass.frame);}
    uint32_t result;
    try{result=forward_dx(kind,slot,native,a);}
    catch(...){if(hasQuery)ctx->End(predicate.p);throw;}
    try{
        if(hasQuery)ctx->End(predicate.p);
        inspectTexture(target,pass.frame,"FinalOutput");
        BOOL visible=FALSE;
        HRESULT hr=hasQuery?ctx->GetData(predicate.p,&visible,sizeof visible,0):E_NOTIMPL;
        __android_log_print(ANDROID_LOG_INFO,"OriTextures","Coverage frame=%u result=%x visible=%d",pass.frame,unsigned(hr),hr==S_OK?int(visible):-1);
    }catch(...){__android_log_print(ANDROID_LOG_INFO,"OriTextures","Coverage unavailable frame=%u",pass.frame);}
    return result;
}
static void sampleBoundTarget(ID3D11DeviceContext *ctx){
    if(!pass.passDraws || !ctx)return;
    unsigned draws=pass.passDraws;
    pass.passDraws=0;
    if(!pass.detailed() && pass.samples>=20)return;
    try {
        if(ctx->GetType()!=D3D11_DEVICE_CONTEXT_IMMEDIATE)return;
        FrameRef<ID3D11RenderTargetView> view;
        ctx->OMGetRenderTargets(1,&view.p,nullptr);
        if(!view.p)return;
        FrameRef<ID3D11Resource> resource;
        view.p->GetResource(&resource.p);
        FrameRef<ID3D11Texture2D> target;
        if(!resource.p || FAILED(resource.p->QueryInterface(__uuidof(ID3D11Texture2D),reinterpret_cast<void**>(&target.p))) || !target.p)return;
        if(pass.detailed()){
            pass.targets++;
            bool screen=pass.screenId==reinterpret_cast<uintptr_t>(target.p);
            (screen?pass.screenDraws:pass.offscreenDraws)+=draws;
            FrameRef<ID3D11PixelShader> ps;
            FrameRef<ID3D11VertexShader> vs;
            FrameRef<ID3D11BlendState> blend;
            ctx->PSGetShader(&ps.p,nullptr,nullptr);
            ctx->VSGetShader(&vs.p,nullptr,nullptr);
            FLOAT factor[4]{};UINT mask=0;
            ctx->OMGetBlendState(&blend.p,factor,&mask);
            unsigned writeMask=15;
            if(blend.p){
                D3D11_BLEND_DESC state{};blend.p->GetDesc(&state);
                writeMask=state.RenderTarget[0].RenderTargetWriteMask;
            }
            D3D11_VIEWPORT vp{};UINT count=1;
            ctx->RSGetViewports(&count,&vp);
            if(!count || vp.Width<=0 || vp.Height<=0)pass.emptyViewport++;
            if(!ps.p || !vs.p)pass.missingShader++;
            if(!mask || !(writeMask&7))pass.maskedOut++;
            if(pass.frame==7000 || screen || pass.targets<=2 || pass.targets%16==0)
                __android_log_print(ANDROID_LOG_INFO,"OriTextures","TargetState frame=%u target=%u screen=%u draws=%u vp=%.1f,%.1f,%.1f,%.1f vs=%u ps=%u mask=%x writes=%x",
                    pass.frame,pass.targets,unsigned(screen),draws,vp.TopLeftX,vp.TopLeftY,vp.Width,vp.Height,
                    unsigned(vs.p!=nullptr),unsigned(ps.p!=nullptr),mask,writeMask);
            if(!screen && pass.frame!=7000 && (pass.samples>=40 || (pass.targets>8 && pass.targets%3)))return;
        }
        HRESULT hr=inspectTexture(target.p,pass.frame,"DrawTarget",pass.targets);
        if(hr==S_OK)pass.samples++;
        else if(FAILED(hr) && pass.changes<4){
            D3D11_TEXTURE2D_DESC d{};target.p->GetDesc(&d);
            __android_log_print(ANDROID_LOG_INFO,"OriTextures","DrawTarget frame=%u fmt=%u error=%x",pass.frame,d.Format,unsigned(hr));
        }
    }catch(...){__android_log_print(ANDROID_LOG_INFO,"OriTextures","DrawTarget frame=%u error=exception",pass.frame);}
}
static void sampleBackBuffer(IDXGISwapChain *sc){
    unsigned n=pass.frame;
    actorInterval(n);
    const bool inspect=passInputEnabled();
    if(pass.enabled()){
        if(inspect){
            try {
                FrameRef<ID3D11Device> dev;
                FrameRef<ID3D11DeviceContext> ctx;
                if(SUCCEEDED(sc->GetDevice(__uuidof(ID3D11Device),reinterpret_cast<void**>(&dev.p))) && dev.p){
                    dev.p->GetImmediateContext(&ctx.p);
                    sampleBoundTarget(ctx.p);
                }
            }catch(...){}
            drainDrawQueries();
            __android_log_print(ANDROID_LOG_INFO,"OriTextures",
                "DiscardStats frame=%u requested=%u retained=%u",n,discardCalls,retainedViews);
        }
        if(oriPipelineStats){
            unsigned counts[3]={};
            oriPipelineStats(counts);
            __android_log_print(ANDROID_LOG_INFO,"OriTextures","Pipelines frame=%u ready=%u invalid=%u failed=%u",
                n,counts[0],counts[1],counts[2]);
        }
        if(inspect && pass.detailed())__android_log_print(ANDROID_LOG_INFO,"OriTextures",
            "TargetStats frame=%u views=%u screenDraws=%u otherDraws=%u emptyViewports=%u missingShaders=%u masked=%u",
            n,pass.targets,pass.screenDraws,pass.offscreenDraws,pass.emptyViewport,pass.missingShader,pass.maskedOut);
        __android_log_print(ANDROID_LOG_INFO,"OriTextures","DrawPass frame=%u draws=%u binds=%u clears=%u copies=%u samples=%u",
            n,pass.draws,pass.changes,pass.clears,pass.copies,pass.samples);
    }
    pass=PassStats{};
    pass.frame=n+1;
    if(!inspect)return;
    if(pass.detailed()){
        // Keep an identity for comparison only. No reference survives a swap chain resize.
        FrameRef<ID3D11Texture2D> screen;
        if(SUCCEEDED(sc->GetBuffer(0,__uuidof(ID3D11Texture2D),reinterpret_cast<void**>(&screen.p))))
            pass.screenId=reinterpret_cast<uintptr_t>(screen.p);
    }
    if(n!=1 && n!=1000 && (n<3000 || n%((n<=6000)?100:500)))return;
    try {
        FrameRef<ID3D11Texture2D> image;
        HRESULT hr=sc->GetBuffer(0,__uuidof(ID3D11Texture2D),reinterpret_cast<void**>(&image.p));
        if(SUCCEEDED(hr) && image.p)hr=inspectTexture(image.p,n,"PrePresent");
        else if(SUCCEEDED(hr))hr=E_FAIL;
        if(FAILED(hr))__android_log_print(ANDROID_LOG_INFO,"OriTextures","PrePresent frame=%u error=%x",n,unsigned(hr));
    } catch(...) {
        __android_log_print(ANDROID_LOG_INFO,"OriTextures","PrePresent frame=%u error=exception",n);
    }
}
}
static void wide(uint16_t *dst,const wchar_t *src,unsigned n) {
    unsigned j=0;
    for(unsigned i=0;i<n && src[i] && j+1<n;i++){
        uint32_t x=src[i];
        if(x<0x10000) dst[j++]=x;
        else if(x<0x110000 && j+2<n) {
            x-=65536; dst[j++]=0xd800+(x>>10); dst[j++]=0xdc00+(x&1023);
        } else dst[j++]=0xfffd;
    }
}
extern "C" __attribute__((visibility("default"))) uint32_t native_dx(
    unsigned kind,unsigned slot,void* native,const uint64_t *a,void **out) {
    try {
        auto obj=static_cast<IUnknown *>(native);
        if(!kind && slot) {
            // The current guest path loads the DXGI 1.1 entry point.
            const auto id=*reinterpret_cast<const GUID*>(a[slot==3?1:0]);
            if(id!=__uuidof(IDXGIFactory) && id!=__uuidof(IDXGIFactory1)) return E_NOINTERFACE;
            return slot==1?CreateDXGIFactory(id,out):slot==2?CreateDXGIFactory1(id,out):CreateDXGIFactory2(a[0],id,out);
        }
        if(!kind) {
            std::lock_guard<std::mutex> creation(dxCreationLock);
            if(std::getenv("ORI_DX_RGBA_TEST")) return E_FAIL;
            ID3D11Device* dev=nullptr;
            ID3D11DeviceContext* ctx=nullptr;
            D3D_FEATURE_LEVEL level{};
            struct Mobile {
                Mobile(){setenv("ORI_DX_MOBILE","1",1);}
                ~Mobile(){unsetenv("ORI_DX_MOBILE");}
            } profile;
            HRESULT hr=D3D11CreateDevice(static_cast<IDXGIAdapter*>(native),
                static_cast<D3D_DRIVER_TYPE>(a[1]),nullptr,a[3],
                reinterpret_cast<const D3D_FEATURE_LEVEL*>(a[4]),a[5],a[6],&dev,&level,&ctx);
            if(SUCCEEDED(hr) && dev && ctx){
                out[0]=dev;out[1]=ctx;
                if(a[8]) *reinterpret_cast<uint32_t*>(a[8])=level;
                return hr;
            }
            if(ctx) ctx->Release();
            if(dev) dev->Release();
            return FAILED(hr)?hr:E_FAIL;
        }
        if(!slot || (kind>=1 && kind<=3 && slot==6) || (kind>=8 && kind<=13 && slot==6)) {
            auto id=*reinterpret_cast<const GUID*>(a[1]);
            unsigned interface_id=identify(id);
            if(!slot && id==__uuidof(IUnknown)) interface_id=kind;
            if(!interface_id) return E_NOINTERFACE;
            out[1]=reinterpret_cast<void*>(uintptr_t(interface_id));
            return !slot?obj->QueryInterface(id,out):static_cast<IDXGIObject*>(native)->GetParent(id,out);
        }
        if(slot==1) return obj->AddRef();
        if(slot==2) return obj->Release();
        if(kind==1) {
            auto f=static_cast<IDXGIFactory1*>(native);
            if(slot==7) return f->EnumAdapters(a[1],reinterpret_cast<IDXGIAdapter**>(out));
            if(slot==10) {
                static_assert(sizeof(DXGI_SWAP_CHAIN_DESC)==72);
                if(!a[1] || !a[2] || !a[4] || !out) return E_INVALIDARG;
                DXGI_SWAP_CHAIN_DESC desc{};
                std::memcpy(&desc,reinterpret_cast<const void*>(a[2]),sizeof desc);
                desc.OutputWindow=reinterpret_cast<HWND>(a[4]);
                desc.Windowed=TRUE;
                desc.Flags&=~DXGI_SWAP_CHAIN_FLAG_ALLOW_MODE_SWITCH;
                return f->CreateSwapChain(reinterpret_cast<IUnknown*>(a[1]),&desc,
                    reinterpret_cast<IDXGISwapChain**>(out));
            }
            if(slot==12) return f->EnumAdapters1(a[1],reinterpret_cast<IDXGIAdapter1**>(out));
            if(slot==13) return f->IsCurrent();
        }
        if(kind==2) {
            auto ad=static_cast<IDXGIAdapter*>(native);
            if(slot==7) return ad->EnumOutputs(a[1],reinterpret_cast<IDXGIOutput**>(out));
            if(slot==8 || slot==10) {
                DXGI_ADAPTER_DESC1 d{};
                IDXGIAdapter1 *ad1=nullptr;
                auto hr=ad->QueryInterface(__uuidof(IDXGIAdapter1),reinterpret_cast<void**>(&ad1));
                if(FAILED(hr)) return hr;
                hr=ad1->GetDesc1(&d); ad1->Release();
                if(FAILED(hr)) return hr;
                if(!a[1]) return E_INVALIDARG;
                auto p=reinterpret_cast<uint8_t*>(a[1]);
                std::memset(p,0,slot==8?304:312);
                wide(reinterpret_cast<uint16_t*>(p),d.Description,128);
                uint32_t ids[]={d.VendorId,d.DeviceId,d.SubSysId,d.Revision};
                uint64_t mem[]={d.DedicatedVideoMemory,d.DedicatedSystemMemory,d.SharedSystemMemory};
                std::memcpy(p+256,ids,16);std::memcpy(p+272,mem,24);
                std::memcpy(p+296,&d.AdapterLuid,8);
                if(slot==10) std::memcpy(p+304,&d.Flags,4);
                return S_OK;
            }
        }
        if(kind==10 || kind==13) {
            auto sc=static_cast<IDXGISwapChain*>(native);
            if(slot==7 || slot==9){
                const auto guid=reinterpret_cast<const GUID*>(a[slot==7?1:2]);
                if(!guid || !out) return E_POINTER;
                unsigned id=identify(*guid);
                if(!id) return E_NOINTERFACE;
                out[1]=reinterpret_cast<void*>(uintptr_t(id));
                return slot==7?sc->GetDevice(*guid,out):sc->GetBuffer(a[1],*guid,out);
            }
            if(slot==8){
                if(a[2]&DXGI_PRESENT_TEST)return sc->Present(a[1],a[2]);
                sampleBackBuffer(sc);
                const auto start=presentStamp();
                const HRESULT result=sc->Present(a[1],a[2]);
                const auto end=presentStamp();
                if(timing.record(start,end,unsigned(a[1]),result==S_OK)){
                    __android_log_print(ANDROID_LOG_INFO,"OriTextures",
                        "PresentTiming frame=%u samples=%u presentUs=%u presentCpuUs=%u outsideUs=%u outsideCpuUs=%u syncMin=%u syncMax=%u inspect=%u",
                        timing.frame,timing.samples,timing.meanUs(timing.present),timing.meanUs(timing.presentCpu),
                        timing.meanUs(timing.outside),timing.meanUs(timing.outsideCpu),
                        timing.syncMin,timing.syncMax,unsigned(passInputEnabled()));
                }
                return result;
            }
            if(slot==10) return a[1]?DXGI_ERROR_NOT_CURRENTLY_AVAILABLE:S_OK;
            if(slot==11){
                if(a[1]) *reinterpret_cast<BOOL*>(a[1])=FALSE;
                if(a[2]) *reinterpret_cast<void**>(a[2])=nullptr;
                return S_OK;
            }
            if(slot==12){
                DXGI_SWAP_CHAIN_DESC desc{};
                if(!a[1]) return E_INVALIDARG;
                auto hr=sc->GetDesc(&desc);
                if(SUCCEEDED(hr)){
                    desc.OutputWindow=reinterpret_cast<HWND>(a[2]);
                    std::memcpy(reinterpret_cast<void*>(a[1]),&desc,sizeof desc);
                }
                return hr;
            }
            if(slot==13) return sc->ResizeBuffers(a[1],a[2],a[3],DXGI_FORMAT(a[4]),a[5]&~DXGI_SWAP_CHAIN_FLAG_ALLOW_MODE_SWITCH);
            if(slot==14) return sc->ResizeTarget(reinterpret_cast<const DXGI_MODE_DESC*>(a[1]));
            if(slot==15) return sc->GetContainingOutput(reinterpret_cast<IDXGIOutput**>(out));
            if(slot==16) return sc->GetFrameStatistics(reinterpret_cast<DXGI_FRAME_STATISTICS*>(a[1]));
            if(slot==17) return sc->GetLastPresentCount(reinterpret_cast<UINT*>(a[1]));
        }
        if(kind==3 && slot==7 && a[1]) {
            auto p=reinterpret_cast<uint8_t*>(a[1]);
            std::memset(p,0,96);
            wide(reinterpret_cast<uint16_t*>(p),L"\\\\.\\DISPLAY1",32);
            const bool fhd=std::getenv("ORI_FHD")!=nullptr;
            int32_t coords[]={0,0,fhd?1920:1280,fhd?1080:720,1,1};
            std::memcpy(p+64,coords,sizeof coords);
            uint64_t monitor=0x4100;std::memcpy(p+88,&monitor,8);
            return S_OK;
        }
        if(kind==3){
            auto output=static_cast<IDXGIOutput*>(native);
            if(slot==8) return output->GetDisplayModeList(DXGI_FORMAT(a[1]),a[2],
                reinterpret_cast<UINT*>(a[3]),reinterpret_cast<DXGI_MODE_DESC*>(a[4]));
            if(slot==9) return output->FindClosestMatchingMode(reinterpret_cast<const DXGI_MODE_DESC*>(a[1]),
                reinterpret_cast<DXGI_MODE_DESC*>(a[2]),reinterpret_cast<IUnknown*>(a[3]));
            if(slot==10) return output->WaitForVBlank();
            if(slot==13) return output->GetGammaControlCapabilities(reinterpret_cast<DXGI_GAMMA_CONTROL_CAPABILITIES*>(a[1]));
            if(slot==18) return output->GetFrameStatistics(reinterpret_cast<DXGI_FRAME_STATISTICS*>(a[1]));
        }
        if((kind==4 || kind==6) && slot==5 && a[1]){
            D3D11_TEXTURE2D_DESC desc;
            std::memcpy(&desc,reinterpret_cast<const void*>(a[1]),sizeof desc);
            const bool large=uint64_t(desc.Width)*desc.Height>=1024*1024;
            if(large)__android_log_print(ANDROID_LOG_INFO,"OriTextures",
                "Create %ux%u mip=%u fmt=%u count=%u usage=%u bind=%x data=%d",
                desc.Width,desc.Height,desc.MipLevels,desc.Format,desc.ArraySize,desc.Usage,desc.BindFlags,a[2]!=0);
            uint32_t result=forward_dx(kind,slot,native,a);
            if(large)__android_log_print(ANDROID_LOG_INFO,"OriTextures","Result %x created=%d",
                result,result==S_OK && a[3] && *reinterpret_cast<ID3D11Texture2D**>(a[3])!=nullptr);
            return result;
        }
        if(kind==5 || kind==7){
            if(kind==7 && (slot==117 || slot==118 || slot==133)){
                discardCalls++;
                // A/B check: keep optional discards of RTVs out of this interval only.
                if(pass.frame>5900 && pass.frame<=6000 && passInputEnabled() && slot!=117 && a[1]){
                    FrameRef<ID3D11RenderTargetView> rtv;
                    auto view=reinterpret_cast<ID3D11View*>(a[1]);
                    if(SUCCEEDED(view->QueryInterface(__uuidof(ID3D11RenderTargetView),reinterpret_cast<void**>(&rtv.p))) && rtv.p){
                        retainedViews++;
                        return S_OK;
                    }
                }
            }
            if(slot==27)activeGuestQueries++;
            if(slot==28 && activeGuestQueries)activeGuestQueries--;
        }
        if(actorEnabled()){
            const bool device=kind==4 || kind==6, context=kind==5 || kind==7;
            if((device && (slot==3 || slot==11 || slot==12 || slot==14 || slot==18)) || (context && slot==14)){
                auto hr=forward_dx(kind,slot,native,a);
                if(device && slot==14 && !FAILED(HRESULT(hr)))actor.created++;
                if(FAILED(HRESULT(hr)) && ++actor.failures<=3)
                    __android_log_print(ANDROID_LOG_INFO,"OriTextures","ActorCall frame=%u kind=%u slot=%u hr=%x",pass.frame,kind,slot,hr);
                return hr;
            }
            unsigned vs=0,ps=0;
            if(context && slot>=12 && slot<=42 && actorCandidate(static_cast<ID3D11DeviceContext*>(native),slot,unsigned(a[1]),vs,ps)){
                if(pass.enabled()){pass.draws++;pass.passDraws++;}
                return actorDraw(kind,slot,native,a,vs,ps);
            }
        }
        if((kind==5 || kind==7) && pass.enabled()){
            if(slot==33 || slot==34 || slot==110){
                if(passInputEnabled())sampleBoundTarget(static_cast<ID3D11DeviceContext*>(native));
                else pass.passDraws=0;
                pass.changes++;
            }else if(slot==12 || slot==13 || slot==20 || slot==21 || (slot>=38 && slot<=40)){
                pass.draws++;pass.passDraws++;
                if(passInputEnabled() && pass.detailed()){
                    auto ctx=static_cast<ID3D11DeviceContext*>(native);
                    FrameRef<ID3D11Texture2D> image;
                    bool screen=finalTarget(ctx,image);
                    unsigned focus=0;
                    if(passInputEnabled() && image.p && pass.probeFrame() &&
                        (screen || pass.passDraws<=3 || pass.passDraws%16==0))
                        focus=oriInspectPixelShader(ctx,image.p,pass.frame,pass.targets+1,pass.passDraws);
                    if(screen)return finalDraw(ctx,image.p,kind,slot,native,a);
                    if(pass.probeFrame() && passInputEnabled() && image.p &&
                       (focus || pass.passDraws==1 || pass.passDraws==3 || pass.passDraws%16==0)){
                        D3D11_TEXTURE2D_DESC desc{};
                        image.p->GetDesc(&desc);
                        if(desc.Width==1280 && desc.Height==720)return probeDraw(ctx,kind,slot,native,a,image.p,focus);
                    }
                }
            }else if(slot==50)pass.clears++;
            else if(slot==46 || slot==47 || slot==57)pass.copies++;
        }
        return forward_dx(kind,slot,native,a);
    } catch(...) {
        return E_FAIL;
    }
}
