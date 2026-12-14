"""Relate DXVK pixel shader identities to the supplied Unity metadata. Store no shader code."""
import collections,hashlib,json,re,sys,struct
from pathlib import Path

SOURCES=("globalgamemanagers.assets","resources.assets","sharedassets0.assets","sharedassets1.assets","sharedassets2.assets",
         "sharedassets3.assets","sharedassets4.assets","sharedassets5.assets","sharedassets8.assets",
         "sharedassets302.assets","sharedassets303.assets","sharedassets307.assets")

def pixel_keys(shader):
    from UnityPy.helpers import CompressionHelper
    from UnityPy.export.ShaderConverter import ShaderProgram,EndianBinaryReader
    for i,platform in enumerate(shader.platforms):
        if int(platform)!=4:continue
        start=shader.offsets[i]
        part=bytes(shader.compressedBlob[start:start+shader.compressedLengths[i]])
        raw=CompressionHelper.decompress_lz4(part,shader.decompressedLengths[i])
        programs=ShaderProgram(EndianBinaryReader(raw,endian="<"),(2018,4,24,0)).m_SubPrograms
        keys={}
        for n,program in enumerate(programs):
            code=program.m_ProgramCode
            j=code.find(b"DXBC",0,32)
            if j<0 or j+32>len(code):continue
            size=struct.unpack_from("<I",code,j+24)[0]
            if size>=32 and j+size<=len(code):
                keys[n]=hashlib.sha1(code[j:j+size]).hexdigest()
        return keys
    return {}

def metadata(name):
    from audit_preloads import serialized,UnityPy
    if name!="globalgamemanagers.assets":return serialized(name)
    # Read only the registered bootstrap metadata, checking the full fingerprint.
    import io
    from guest_inputs import GAME,FILES
    relative,digest=FILES["unity-managers.bin"]
    data=(GAME/relative).read_bytes()
    if hashlib.sha256(data).hexdigest()!=digest:raise RuntimeError("Bootstrap mismatch")
    return UnityPy.Environment().load_file(io.BytesIO(data),name=name)

def match(wanted,files=SOURCES):
    result={}
    for file in files:
        src=metadata(file)
        for obj in src.objects.values():
            if obj.type.name!="Shader":continue
            shader=obj.read()
            keys=pixel_keys(shader)
            if not wanted.intersection(keys.values()):continue
            for sub in shader.m_ParsedForm.m_SubShaders:
                for i,p in enumerate(sub.m_Passes):
                    names={v:k for k,v in p.m_NameIndices}
                    for q in p.progFragment.m_SubPrograms:
                        key=keys.get(q.m_BlobIndex)
                        if key not in wanted:continue
                        slots={t.m_Index:names.get(t.m_NameIndex) for t in q.m_TextureParams}
                        binds={b.m_NameIndex:b.m_Index for b in q.m_ConstantBufferBindings}
                        constants={binds[b.m_NameIndex]:{v.m_Index:names.get(v.m_NameIndex)
                            for v in b.m_VectorParams} for b in q.m_ConstantBuffers if b.m_NameIndex in binds}
                        row=dict(file=file,shader=shader.m_ParsedForm.m_Name,pass_index=i,slots=slots,constants=constants)
                        choices=result.setdefault(key,[])
                        if row not in choices:choices.append(row)
        del src
    return result

if __name__=="__main__":
    from render_metrics import summarize
    path=Path(sys.argv[1])
    observations=summarize(path.read_text(encoding="utf8"))
    wanted={r['digest'] for frame in observations.values() for r in frame.get("programs",[])}
    if not wanted:raise SystemExit("No shader signatures in log")
    results=match(wanted)
    path.with_suffix(".programs.json").write_text(json.dumps(results,indent=2),encoding="utf8")
    print("Matched",len(results),"of",len(wanted),"distinct shaders")
