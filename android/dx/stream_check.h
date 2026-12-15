// Three known positions, two attributes, the same output stride as the skinned buffer.
static int checkStream(ID3D11Device *dev, ID3D11DeviceContext *ctx){
    ID3D11VertexShader *vs=nullptr;
    ID3D11GeometryShader *gs=nullptr;
    ID3D11Buffer *gpu=nullptr,*read=nullptr;
    D3D11_SO_DECLARATION_ENTRY outputs[]={{0,"TEXCOORD",0,0,3,0},{0,"TEXCOORD",1,0,3,0}};
    UINT stride=24,offset=0;
    CHECK(dev->CreateVertexShader(hdr_streamVertex,sizeof(hdr_streamVertex),nullptr,&vs));
    CHECK(dev->CreateGeometryShaderWithStreamOutput(hdr_streamVertex,sizeof(hdr_streamVertex),
        outputs,2,&stride,1,D3D11_SO_NO_RASTERIZED_STREAM,nullptr,&gs));
    D3D11_BUFFER_DESC d{};
    d.ByteWidth=3*stride;
    d.BindFlags=D3D11_BIND_VERTEX_BUFFER|D3D11_BIND_STREAM_OUTPUT;
    CHECK(dev->CreateBuffer(&d,nullptr,&gpu));
    d.Usage=D3D11_USAGE_STAGING;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;d.BindFlags=0;
    CHECK(dev->CreateBuffer(&d,nullptr,&read));
    ctx->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_POINTLIST);
    ctx->VSSetShader(vs,nullptr,0);
    ctx->GSSetShader(gs,nullptr,0);
    ctx->SOSetTargets(1,&gpu,&offset);
    ctx->Draw(3,0);
    ctx->SOSetTargets(0,nullptr,nullptr);
    ctx->GSSetShader(nullptr,nullptr,0);
    ctx->VSSetShader(nullptr,nullptr,0);
    ctx->CopyResource(read,gpu);
    D3D11_MAPPED_SUBRESOURCE mapped{};
    CHECK(ctx->Map(read,0,D3D11_MAP_READ,0,&mapped));
    unsigned matches=0, zeros=0;
    for(unsigned i=0;i<3;i++){
        const float *row=static_cast<const float*>(mapped.pData)+i*6;
        for(unsigned k=0;k<6;k++){
            matches+=row[k]==float(i*8+1+k);
            zeros+=row[k]==0;
        }
    }
    ctx->Unmap(read,0);
    read->Release();gpu->Release();gs->Release();vs->Release();
    printf("Stream 0: %u/18 correct, %u zero\n",matches,zeros);
    return matches==18?0:7;
}
