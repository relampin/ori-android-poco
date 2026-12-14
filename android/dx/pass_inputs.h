#pragma once
// Only used on the diagnostic frames. Keep aggregates, never texture data or guest addresses.
struct PassInputs {
    unsigned frame=0;
    unsigned textures=0;
    uintptr_t sampled[64]={};
    bool seen(uintptr_t key)const{
        for(unsigned i=0;i<textures;i++)if(sampled[i]==key)return true;
        return false;
    }
};
static thread_local PassInputs probeInputs;
static bool passInputEnabled(){
    static const bool enabled=std::getenv("ORI_PASS_INPUTS")!=nullptr;
    return enabled;
}
static void samplePixelInputs(ID3D11DeviceContext *ctx,unsigned focus=0){
    if(probeInputs.frame!=pass.frame){
        probeInputs=PassInputs{};
        probeInputs.frame=pass.frame;
    }
    if(!focus && probeInputs.textures>=64)return;
    for(unsigned i=0;i<12 && (focus || probeInputs.textures<64);i++){
        if(focus && !(focus&(1u<<i)))continue;
        FrameRef<ID3D11ShaderResourceView> srv;
        FrameRef<ID3D11Resource> res;
        FrameRef<ID3D11Texture2D> tex;
        ctx->PSGetShaderResources(i,1,&srv.p);
        if(!srv.p)continue;
        srv.p->GetResource(&res.p);
        if(!res.p || FAILED(res.p->QueryInterface(__uuidof(ID3D11Texture2D),reinterpret_cast<void**>(&tex.p))) || !tex.p)continue;
        uintptr_t key=reinterpret_cast<uintptr_t>(tex.p);
        if(!focus && probeInputs.seen(key))continue;
        D3D11_TEXTURE2D_DESC d{};
        tex.p->GetDesc(&d);
        if(d.Width<4 || d.Height<4 || d.ArraySize!=1 || d.SampleDesc.Count!=1)continue;
        if(d.BindFlags&D3D11_BIND_DEPTH_STENCIL)continue;
        if(uint64_t(d.Width)*d.Height>2048*2048)continue;
        if(!focus)probeInputs.sampled[probeInputs.textures++]=key;
        if(focus){
            D3D11_SHADER_RESOURCE_VIEW_DESC view{};
            srv.p->GetDesc(&view);
            __android_log_print(ANDROID_LOG_INFO,"OriTextures","StageView frame=%u target=%u draw=%u slot=%u format=%u type=%u mip=%u",
                pass.frame,pass.targets+1,pass.passDraws,i,unsigned(view.Format),unsigned(view.ViewDimension),
                view.ViewDimension==D3D11_SRV_DIMENSION_TEXTURE2D?view.Texture2D.MostDetailedMip:~0u);
        }
        char tag[112];
        std::snprintf(tag,sizeof tag,"%s target=%u draw=%u slot=%u rt=%u mips=%u",focus?"StageInput":"ShaderInput",pass.targets+1,
            pass.passDraws,i,!!(d.BindFlags&D3D11_BIND_RENDER_TARGET),d.MipLevels);
        HRESULT hr=inspectTexture(tex.p,pass.frame,tag);
        if(hr!=S_OK)__android_log_print(ANDROID_LOG_INFO,"OriTextures","%s frame=%u fmt=%u skipped=%x",tag,pass.frame,d.Format,unsigned(hr));
    }
}
// GetData immediately after End usually returns S_FALSE. Read once after
// the last staging copy, without waiting on a loop or submitting extra draws.
struct DrawQueries {
    struct Item { ID3D11Predicate *query; unsigned frame,target,draw,slot,count; };
    Item items[160]{};
    unsigned size=0;
    ~DrawQueries(){while(size)items[--size].query->Release();}
};
static thread_local DrawQueries pendingDraws;
static void drainDrawQueries(){
    if(!pendingDraws.size)return;
    FrameRef<ID3D11Device> dev;
    FrameRef<ID3D11DeviceContext> ctx;
    try{
        pendingDraws.items[0].query->GetDevice(&dev.p);
        if(dev.p)dev.p->GetImmediateContext(&ctx.p);
    }catch(...){}
    for(unsigned i=0;i<pendingDraws.size;i++){
        const auto &q=pendingDraws.items[i];
        BOOL visible=FALSE;
        HRESULT hr=E_FAIL;
        try{if(ctx.p)hr=ctx.p->GetData(q.query,&visible,sizeof visible,D3D11_ASYNC_GETDATA_DONOTFLUSH);}catch(...){}
        __android_log_print(ANDROID_LOG_INFO,"OriTextures","SceneDraw frame=%u target=%u draw=%u slot=%u count=%u result=%x visible=%d",
            q.frame,q.target,q.draw,q.slot,q.count,unsigned(hr),hr==S_OK?int(visible):-1);
        q.query->Release();
    }
    pendingDraws.size=0;
}
// Coverage is queried for a bounded set of real calls. The original draw runs exactly once.
static void sampleStageTarget(ID3D11Texture2D *dest,const char *phase){
    char label[96];
    std::snprintf(label,sizeof label,"Stage%s target=%u draw=%u",phase,pass.targets+1,pass.passDraws);
    HRESULT hr=inspectTexture(dest,pass.frame,label);
    if(hr!=S_OK)__android_log_print(ANDROID_LOG_INFO,"OriTextures","%s frame=%u skipped=%x",label,pass.frame,unsigned(hr));
}
static void stageState(ID3D11DeviceContext *ctx){
    FrameRef<ID3D11BlendState> blend;
    FrameRef<ID3D11DepthStencilView> depth;
    FrameRef<ID3D11DepthStencilState> state;
    ID3D11RenderTargetView *views[8]={};
    ctx->OMGetRenderTargets(8,views,&depth.p);
    unsigned targets=0;
    for(unsigned i=0;i<8;i++)if(views[i]){targets|=1u<<i;views[i]->Release();}
    UINT ref=0,mask=0;
    FLOAT factor[4]={};
    ctx->OMGetDepthStencilState(&state.p,&ref);
    ctx->OMGetBlendState(&blend.p,factor,&mask);
    D3D11_BLEND_DESC bd{};D3D11_DEPTH_STENCIL_DESC ds{};
    ds.DepthEnable=TRUE;bd.RenderTarget[0].RenderTargetWriteMask=15;
    if(state.p)state.p->GetDesc(&ds);
    if(blend.p)blend.p->GetDesc(&bd);
    const auto& b=bd.RenderTarget[0];
    __android_log_print(ANDROID_LOG_INFO,"OriTextures",
        "StageState frame=%u target=%u draw=%u rtvs=%x depth=%d stencil=%d blend=%d src=%u dst=%u writes=%x mask=%x op=%u",
        pass.frame,pass.targets+1,pass.passDraws,targets,int(depth.p && ds.DepthEnable),int(depth.p && ds.StencilEnable),
        int(b.BlendEnable),unsigned(b.SrcBlend),unsigned(b.DestBlend),unsigned(b.RenderTargetWriteMask),mask,unsigned(b.BlendOp));
}
// Offscreen, opt-in comparison. Observe the real result first, then pass just
// the input RGB on to the next stage in the selected frames. No binding changes.
static bool passThroughProbe(ID3D11DeviceContext *ctx,ID3D11Texture2D *dest,unsigned index){
    FrameRef<ID3D11ShaderResourceView> srv;
    FrameRef<ID3D11Resource> res;
    FrameRef<ID3D11Texture2D> src;
    ctx->PSGetShaderResources(index,1,&srv.p);
    if(!srv.p)return false;
    srv.p->GetResource(&res.p);
    if(!res.p || FAILED(res.p->QueryInterface(__uuidof(ID3D11Texture2D),reinterpret_cast<void**>(&src.p))) ||
       !src.p || src.p==dest)return false;
    D3D11_TEXTURE2D_DESC from{},to{};
    src.p->GetDesc(&from);dest->GetDesc(&to);
    auto exact=[](const D3D11_TEXTURE2D_DESC& d){
        return d.Format==DXGI_FORMAT_R11G11B10_FLOAT && d.Width==1280 && d.Height==720 &&
               d.ArraySize==1 && d.SampleDesc.Count==1 && d.MipLevels==1 && d.Usage==D3D11_USAGE_DEFAULT;
    };
    if(!exact(from) || !exact(to))return false;
    ctx->CopyResource(dest,src.p);
    sampleStageTarget(dest,"Relay");
    return true;
}
static uint32_t probeDraw(ID3D11DeviceContext *ctx,unsigned kind,unsigned slot,void *native,const uint64_t *a,ID3D11Texture2D *dest,unsigned focus){
    FrameRef<ID3D11Predicate> predicate;
    bool begun=false;
    try{
        if(ctx->GetType()==D3D11_DEVICE_CONTEXT_IMMEDIATE && !activeGuestQueries){
            if(focus){
                stageState(ctx);
                sampleStageTarget(dest,"Before");
                samplePixelInputs(ctx,focus);
            }
            samplePixelInputs(ctx);
            FrameRef<ID3D11Device> dev;
            ctx->GetDevice(&dev.p);
            D3D11_QUERY_DESC info{D3D11_QUERY_OCCLUSION_PREDICATE,0};
            if(dev.p && SUCCEEDED(dev.p->CreatePredicate(&info,&predicate.p)) && predicate.p){
                ctx->Begin(predicate.p);begun=true;
            }
        }
    }catch(...){__android_log_print(ANDROID_LOG_INFO,"OriTextures","Input probe failed frame=%u",pass.frame);}
    uint32_t result;
    try{result=forward_dx(kind,slot,native,a);}
    catch(...){if(begun)ctx->End(predicate.p);throw;}
    try{
        if(begun)ctx->End(predicate.p);
        if(focus && !activeGuestQueries)sampleStageTarget(dest,"After");
        const unsigned relay=(focus>>16)&3u;
        if(begun && relay && (focus&(1u<<(relay-1)))){
            bool ok=passThroughProbe(ctx,dest,relay-1);
            __android_log_print(ANDROID_LOG_INFO,"OriTextures",
                "ProbeRelay frame=%u target=%u draw=%u slot=%u submitted=%u",
                pass.frame,pass.targets+1,pass.passDraws,relay-1,unsigned(ok));
        }
        if(begun && pendingDraws.size<sizeof(pendingDraws.items)/sizeof(pendingDraws.items[0])){
            pendingDraws.items[pendingDraws.size++]={predicate.p,pass.frame,pass.targets+1,pass.passDraws,slot,slot<=21?unsigned(a[1]):0};
            predicate.p=nullptr;
            return result;
        }
        BOOL visible=FALSE;
        HRESULT hr=begun?ctx->GetData(predicate.p,&visible,sizeof visible,0):E_NOTIMPL;
        __android_log_print(ANDROID_LOG_INFO,"OriTextures","SceneDraw frame=%u target=%u draw=%u slot=%u count=%u result=%x visible=%d",
            pass.frame,pass.targets+1,pass.passDraws,slot,slot<=21?unsigned(a[1]):0,unsigned(hr),hr==S_OK?int(visible):-1);
    }catch(...){__android_log_print(ANDROID_LOG_INFO,"OriTextures","Scene query failed frame=%u",pass.frame);}
    return result;
}
