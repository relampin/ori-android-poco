// Opt-in draw audit. Only hashes, dimensions and aggregate measurements leave the GPU.
extern "C" void oriActorKeys(ID3D11DeviceContext*,unsigned*,unsigned*) noexcept;
static bool actorEnabled(){
    static const bool active=std::getenv("ORI_ACTOR_DRAW")!=nullptr;
    return active;
}
struct ActorStats {
    unsigned indexed=0,matched=0,shaders=0,indirect=0,dispatch=0,so=0,created=0,failures=0,series=0;
};
static thread_local ActorStats actor;
static void actorInterval(unsigned frame){
    if(!actorEnabled() || frame%200)return;
    __android_log_print(ANDROID_LOG_INFO,"OriTextures",
        "ActorWindow frame=%u indexed=%u matched=%u main=%u indirect=%u dispatch=%u so=%u gsCreated=%u failures=%u",
        frame,actor.indexed,actor.matched,actor.shaders,actor.indirect,actor.dispatch,actor.so,actor.created,actor.failures);
    actor=ActorStats{};
}
static bool actorCandidate(ID3D11DeviceContext *ctx,unsigned slot,unsigned count,unsigned &vs,unsigned &ps){
    if(slot==41 || slot==42)actor.dispatch++;
    if(slot==37 && count)actor.so++;
    bool indexed=slot==12 || slot==20;
    bool indirect=slot==39 || slot==40;
    if(indexed)actor.indexed++;
    if(indirect)actor.indirect++;
    bool mesh=indexed && count==48600;
    if(mesh)actor.matched++;
    if(!mesh && !(pass.frame%200==0 && (indexed || indirect || slot==13 || slot==21 || slot==38)))return false;
    oriActorKeys(ctx,&vs,&ps);
    bool main=ps==0xdc45c97c || ps==0x1d39f8f6 || ps==0x85a4b315 || ps==0x1d5bb719;
    if(main)actor.shaders++;
    if(!main && !mesh)return false;
    if(actor.series>=4 || ctx->GetType()!=D3D11_DEVICE_CONTEXT_IMMEDIATE)return false;
    actor.series++;
    return true;
}
// A staging copy is only made for a bounded number of matching draws per 200 frames.
template<class Inspect>
static bool inspectBytes(ID3D11DeviceContext *ctx,ID3D11Buffer *src,UINT start,UINT bytes,Inspect fn){
    if(!src || !bytes || bytes>4194304)return false;
    D3D11_BUFFER_DESC desc{};src->GetDesc(&desc);
    if(start>desc.ByteWidth || bytes>desc.ByteWidth-start)return false;
    FrameRef<ID3D11Device> dev;
    ctx->GetDevice(&dev.p);
    desc={};desc.ByteWidth=bytes;desc.Usage=D3D11_USAGE_STAGING;desc.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
    FrameRef<ID3D11Buffer> temp;
    if(!dev.p || FAILED(dev.p->CreateBuffer(&desc,nullptr,&temp.p)) || !temp.p)return false;
    D3D11_BOX box{start,0,0,start+bytes,1,1};
    ctx->CopySubresourceRegion(temp.p,0,0,0,0,src,0,&box);
    D3D11_MAPPED_SUBRESOURCE map{};
    if(FAILED(ctx->Map(temp.p,0,D3D11_MAP_READ,0,&map)))return false;
    if(map.pData)fn(static_cast<const uint8_t*>(map.pData));
    ctx->Unmap(temp.p,0);
    return map.pData!=nullptr;
}
static void inspectActor(ID3D11DeviceContext *ctx,unsigned slot,const uint64_t *a,unsigned vs,unsigned ps){
    UINT stride=0,offset=0,io=0;
    FrameRef<ID3D11Buffer> ib,vb;
    DXGI_FORMAT format{};
    ctx->IAGetIndexBuffer(&ib.p,&format,&io);
    ctx->IAGetVertexBuffers(0,1,&vb.p,&stride,&offset);
    D3D11_BUFFER_DESC d{};
    if(vb.p)vb.p->GetDesc(&d);
    const bool indexed=slot==12 || slot==20;
    UINT start=indexed?UINT(a[slot==12?2:3]):0;
    int base=indexed?int(a[slot==12?3:4]):0;
    unsigned hash=0,n=0,bad=0;
    if(indexed && unsigned(a[1])==48600 && format==DXGI_FORMAT_R16_UINT && start<=(UINT32_MAX-io)/2)
        inspectBytes(ctx,ib.p,io+start*2,97200,[&](const uint8_t *p){
            hash=2166136261u;
            for(unsigned i=0;i<97200;i++)hash=(hash^p[i])*16777619u;
        });
    float lo[3]{},hi[3]{};
    int64_t begin=int64_t(offset)+int64_t(base)*stride;
    if(begin>=0 && begin<d.ByteWidth && stride>=12 && stride<=256){
        unsigned limit=(d.ByteWidth-UINT(begin))/stride;
        if(limit>9016)limit=9016;
        inspectBytes(ctx,vb.p,UINT(begin),limit*stride,[&](const uint8_t *p){
            for(unsigned i=0;i<limit;i++){
                float v[3];std::memcpy(v,p+stride*i,sizeof v);
                if(!__builtin_isfinite(v[0]) || !__builtin_isfinite(v[1]) || !__builtin_isfinite(v[2])){bad++;continue;}
                for(int k=0;k<3;k++){
                    if(!n || v[k]<lo[k])lo[k]=v[k];
                    if(!n || v[k]>hi[k])hi[k]=v[k];
                }
                n++;
            }
        });
    }
    __android_log_print(ANDROID_LOG_INFO,"OriTextures",
        "ActorMesh frame=%u slot=%u count=%u vs=%08x ps=%08x ib=%08x vb=%u bind=%x stride=%u base=%d finite=%u bad=%u span=%.4g,%.4g,%.4g",
        pass.frame,slot,slot<=21?unsigned(a[1]):0,vs,ps,hash,d.ByteWidth,d.BindFlags,stride,base,n,bad,
        hi[0]-lo[0],hi[1]-lo[1],hi[2]-lo[2]);
    UINT width[3]{};
    for(UINT i=0;i<3;i++){
        FrameRef<ID3D11ShaderResourceView> srv;FrameRef<ID3D11Resource> res;FrameRef<ID3D11Texture2D> tex;
        ctx->PSGetShaderResources(i,1,&srv.p);
        if(srv.p)srv.p->GetResource(&res.p);
        if(res.p && SUCCEEDED(res.p->QueryInterface(__uuidof(ID3D11Texture2D),reinterpret_cast<void**>(&tex.p))) && tex.p){
            D3D11_TEXTURE2D_DESC td{};tex.p->GetDesc(&td);width[i]=td.Width;
        }
    }
    FrameRef<ID3D11DepthStencilState> depth;
    FrameRef<ID3D11RasterizerState> raster;
    FrameRef<ID3D11BlendState> blend;
    D3D11_DEPTH_STENCIL_DESC zd{};D3D11_RASTERIZER_DESC rd{};D3D11_BLEND_DESC bd{};
    ctx->OMGetDepthStencilState(&depth.p,nullptr);if(depth.p)depth.p->GetDesc(&zd);
    ctx->RSGetState(&raster.p);if(raster.p)raster.p->GetDesc(&rd);
    ctx->OMGetBlendState(&blend.p,nullptr,nullptr);if(blend.p)blend.p->GetDesc(&bd);
    FrameRef<ID3D11Buffer> c0,c1;
    ctx->PSGetConstantBuffers(0,1,&c0.p);ctx->PSGetConstantBuffers(1,1,&c1.p);
    auto flag=[&](ID3D11Buffer *cb,unsigned off){
        int result=-1;
        inspectBytes(ctx,cb,off,4,[&](const uint8_t *p){
            float f;std::memcpy(&f,p,4);
            result=!__builtin_isfinite(f)?3:f<=0?0:f<=1?1:2;
        });
        return result;
    };
    __android_log_print(ANDROID_LOG_INFO,"OriTextures",
        "ActorState frame=%u tex=%u,%u,%u z=%u stencil=%d cull=%u mask=%x cutoffClass=%d alphaClass=%d globalClass=%d reflectionClass=%d",
        pass.frame,width[0],width[1],width[2],depth.p?(zd.DepthEnable?unsigned(zd.DepthFunc):0):2,
        int(zd.StencilEnable),raster.p?unsigned(rd.CullMode):3,blend.p?unsigned(bd.RenderTarget[0].RenderTargetWriteMask):15,
        flag(c0.p,208),flag(c1.p,412),flag(c0.p,4),flag(c1.p,320));
}
static uint32_t actorDraw(unsigned kind,unsigned slot,void *native,const uint64_t *a,unsigned vs,unsigned ps){
    auto ctx=static_cast<ID3D11DeviceContext*>(native);
    FrameRef<ID3D11Query> q;
    bool began=false;
    try{
        inspectActor(ctx,slot,a,vs,ps);
        FrameRef<ID3D11Device> dev;ctx->GetDevice(&dev.p);
        D3D11_QUERY_DESC desc{D3D11_QUERY_OCCLUSION,0};
        if(!activeGuestQueries && dev.p && SUCCEEDED(dev.p->CreateQuery(&desc,&q.p)) && q.p){
            ctx->Begin(q.p);began=true;
        }
    }catch(...){}
    uint32_t result;
    try{result=forward_dx(kind,slot,native,a);}
    catch(...){if(began)ctx->End(q.p);throw;}
    try{
        UINT64 samples=0;HRESULT hr=E_NOTIMPL;
        if(began){
            ctx->End(q.p);ctx->Flush();
            for(unsigned i=0;i<100;i++){
                hr=ctx->GetData(q.p,&samples,sizeof samples,0);
                if(hr!=S_FALSE)break;
                timespec delay{0,1000000};nanosleep(&delay,nullptr);
            }
        }
        __android_log_print(ANDROID_LOG_INFO,"OriTextures","ActorCoverage frame=%u ps=%08x hr=%x samples=%lld",
            pass.frame,ps,unsigned(hr),hr==S_OK?(long long)samples:-1ll);
    }catch(...){}
    return result;
}
