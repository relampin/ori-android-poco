// Check the Android native window path separately from the guest Unity renderer.
#include <android/native_window_jni.h>
#include <d3d11.h>
#include <cstdio>
#include <cstdlib>
#include <mutex>
#include <exception>

std::mutex dxCreationLock;
namespace {
template<class T> struct Obj {
    T* p=nullptr;
    ~Obj(){ if(p) p->Release(); }
    T* operator->() const {return p;}
};
struct Output {
    ANativeWindow* window=nullptr;
    Obj<ID3D11Device> dev;
    Obj<ID3D11DeviceContext> ctx;
    Obj<IDXGISwapChain> swap;
    Obj<ID3D11Texture2D> buffer,strip;
    Obj<ID3D11RenderTargetView> rtv;
    D3D_FEATURE_LEVEL level{};
    HRESULT draw(unsigned w,unsigned h) {
        DXGI_SWAP_CHAIN_DESC desc={};
        desc.BufferDesc.Width=w; desc.BufferDesc.Height=h;
        desc.BufferDesc.Format=DXGI_FORMAT_R8G8B8A8_UNORM;
        desc.SampleDesc.Count=1;
        desc.BufferUsage=DXGI_USAGE_RENDER_TARGET_OUTPUT;
        desc.BufferCount=2;
        desc.OutputWindow=reinterpret_cast<HWND>(window);
        desc.Windowed=TRUE;
        desc.SwapEffect=DXGI_SWAP_EFFECT_DISCARD;
        const D3D_FEATURE_LEVEL levels[]={D3D_FEATURE_LEVEL_11_0,D3D_FEATURE_LEVEL_10_0};
#define TRY_HR(expr) do { HRESULT hr=(expr); if(FAILED(hr))return hr; } while(0)
        TRY_HR(D3D11CreateDeviceAndSwapChain(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,
               levels,2,D3D11_SDK_VERSION,&desc,&swap.p,&dev.p,&level,&ctx.p));
        TRY_HR(swap->GetBuffer(0,__uuidof(ID3D11Texture2D),reinterpret_cast<void**>(&buffer.p)));
        D3D11_TEXTURE2D_DESC td={};
        td.Width=(w+2)/3; td.Height=h;
        td.Format=desc.BufferDesc.Format; td.SampleDesc.Count=td.ArraySize=td.MipLevels=1;
        td.BindFlags=D3D11_BIND_RENDER_TARGET;
        TRY_HR(dev->CreateTexture2D(&td,nullptr,&strip.p));
        TRY_HR(dev->CreateRenderTargetView(strip.p,nullptr,&rtv.p));
        const float colors[][4]={{47/255.f,217/255.f,193/255.f,1},{56/255.f,107/255.f,240/255.f,1},{1,184/255.f,82/255.f,1}};
        for(unsigned i=0;i<3;i++){
            unsigned x=i*w/3;
            D3D11_BOX box={0,0,0,(i+1)*w/3-x,h,1};
            ctx->ClearRenderTargetView(rtv.p,colors[i]);
            ctx->CopySubresourceRegion(buffer.p,0,x,0,0,strip.p,0,&box);
        }
        TRY_HR(swap->Present(1,0));
        ctx->Flush();
        return S_OK;
    }
};
Output* current;
std::mutex lock;
void shutdown(){
    if(current){
        auto window=current->window;
        delete current;
        current=nullptr;
        if(window) ANativeWindow_release(window);
    }
}
}
extern "C" JNIEXPORT jstring JNICALL
Java_com_poiopro_orinative_MainActivity_presentDX(JNIEnv* env,jclass,jobject surface) {
    std::lock_guard<std::mutex> guard(lock);
    shutdown();
    if(!surface) return nullptr;
    char status[112];
    try {
        current=new Output();
        current->window=ANativeWindow_fromSurface(env,surface);
        if(!current->window) {shutdown(); return env->NewStringUTF("No Android surface");}
        int w=ANativeWindow_getWidth(current->window),h=ANativeWindow_getHeight(current->window);
        // Private to this Android process. No full feature level is promised to Unity.
        std::lock_guard<std::mutex> creation(dxCreationLock);
        setenv("ORI_DX_RGBA_TEST","1",1);
        setenv("DXVK_STATE_CACHE","0",1);
        auto hr=(w>3&&h>0)?current->draw(w,h):E_INVALIDARG;
        unsetenv("ORI_DX_RGBA_TEST");
        if(FAILED(hr)) {
            snprintf(status,sizeof status,"DXGI HRESULT %08x",unsigned(hr));
            shutdown();
        } else snprintf(status,sizeof status,"OK %d x %d",w,h);
        return env->NewStringUTF(status);
    } catch(...) {
        unsetenv("ORI_DX_RGBA_TEST");
        shutdown();
        return env->NewStringUTF("DXGI presentation exception");
    }
}
