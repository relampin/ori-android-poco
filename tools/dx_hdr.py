"""Compile an independent two-colour D3D11 test. No game assets or shader inputs."""
import ctypes as c
import os

SOURCE=b"""
struct StreamVertex {float3 a:TEXCOORD0;float3 b:TEXCOORD1;};
StreamVertex streamVertex(uint i:SV_VertexID){
    StreamVertex v;
    v.a=i*8+float3(1,2,3);
    v.b=i*8+float3(4,5,6);
    return v;
}
struct Vertex {float4 pos:SV_Position;float2 uv:TEXCOORD0;};
Vertex makeVertex(uint i:SV_VertexID){
    Vertex v;
    v.uv=float2((i<<1)&2,i&2);
    v.pos=float4(v.uv*float2(2,-2)+float2(-1,1),0,1);
    return v;
}
float4 split(Vertex v):SV_Target{
    return v.uv.x<0.5 ? float4(1,0,1,1) : float4(0,1,0,1);
}
cbuffer Params:register(b0){float4 factor:packoffset(c5);};
Texture2D<float4> source:register(t0);
SamplerState sampler0:register(s0);
float4 samplePass(Vertex v):SV_Target{
    return float4(source.Sample(sampler0,v.uv).rgb * factor.rgb,1);
}
"""

def compile_test(header):
    ptr=c.c_void_p
    def blob(obj):
        if not obj:return b""
        table=c.cast(obj,c.POINTER(c.POINTER(ptr)))[0]
        def call(n,result):
            return c.WINFUNCTYPE(result,ptr)(table[n])(obj)
        try:return c.string_at(call(3,ptr),call(4,c.c_size_t))
        finally:call(2,c.c_ulong)
    compiler=c.WinDLL("d3dcompiler_47.dll",winmode=0x800).D3DCompile
    compiler.argtypes=[c.c_char_p,c.c_size_t,c.c_char_p,ptr,ptr,c.c_char_p,c.c_char_p,
                       c.c_uint,c.c_uint,c.POINTER(ptr),c.POINTER(ptr)]
    compiler.restype=c.c_int32
    mode=os.environ.get("ORI_HDR_TEST","linear")
    variants={"linear":SOURCE,"texture":SOURCE.replace(b" * factor.rgb",b""),
              "load":SOURCE.replace(b"source.Sample(sampler0,v.uv).rgb * factor.rgb",b"source.Load(int3(v.pos.xy,0)).rgb"),
              "constant":SOURCE.replace(b"source.Sample(sampler0,v.uv).rgb * factor.rgb",b"factor.rgb"),
              "rgba":SOURCE,"point":SOURCE,"copy":SOURCE,"flush":SOURCE,"upload":SOURCE,
              "unbind":SOURCE,"static":SOURCE}
    program=variants[mode]
    lines=["#pragma once","#define CONTROL_"+mode.upper()+" 1"]
    for entry,profile in (("streamVertex","vs_5_0"),("makeVertex","vs_5_0"),("split","ps_5_0"),("samplePass","ps_5_0")):
        code,err=ptr(),ptr()
        result=compiler(program,len(program),None,None,None,entry.encode(),profile.encode(),0,0,c.byref(code),c.byref(err))
        compiled,reason=blob(code),blob(err)
        if result<0 or not compiled.startswith(b"DXBC"):raise RuntimeError(reason)
        lines.append("alignas(4) static const unsigned char hdr_"+entry+"[]={"+",".join(map(str,compiled))+"};")
    header.write_text("\n".join(lines)+"\n",encoding="ascii")
