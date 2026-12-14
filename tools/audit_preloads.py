"""Check the preload object references of the supplied scenes without opening unrelated files."""
import collections
import gc
import hashlib
import io
import json
import sys
from build import OUT,LOCAL
from managed_inputs import GAME,SUPPLIED,digest
from scene_bundle import PACK,PACK_SHA,manifest
sys.path.insert(0,str(LOCAL/"reader"))
import UnityPy
from UnityPy.enums import TextureFormat

BOOTSTRAP={"globalgamemanagers.assets","library/unity default resources","resources/unity_builtin_extra"}
PARTS={n:(off,nbytes,sha) for n,off,nbytes,sha in manifest()}

def serialized(name):
    if name in PARTS:
        off,nbytes,sha=PARTS[name]
        with PACK.open("rb") as f:
            f.seek(off)
            data=f.read(nbytes)
    else:
        path,sha=SUPPLIED[name]
        data=(GAME/path).read_bytes()
    if hashlib.sha256(data).hexdigest()!=sha:raise RuntimeError("File mismatch: "+name)
    # Never resolve dependencies by scanning the Steam directory.
    return UnityPy.Environment().load_file(io.BytesIO(data),name=name)

def normalize(name):
    return name.replace("\\","/").lower()

def references(name):
    src=serialized(name)
    external=[name]+[normalize(e.path) for e in src.externals]
    refs=[]
    for obj in src.objects.values():
        if obj.type.name!="PreloadData":continue
        for ref in obj.read().m_Assets:
            if not 0<=ref.m_FileID<len(external):raise ValueError("Invalid external file index")
            if ref.m_PathID:refs.append((external[ref.m_FileID],ref.m_PathID))
    if not refs:raise RuntimeError("Empty preload list")
    return refs

def main():
    if digest(PACK)!=PACK_SHA:raise ValueError("Archive mismatch")
    result={}
    streams={n.lower():(GAME/path,sha) for n,(path,sha) in SUPPLIED.items() if n.lower().endswith(".ress")}
    checked=set()
    textures={}
    budgets={cap:dict(rgba8_bytes=0,textures_reduced=0) for cap in [4096,2048,1024]}
    external={}
    seen=set()
    by_file=collections.defaultdict(list)
    for scene in (304,307):
        refs=references("sharedassets%d.assets"%scene)
        result[scene]=dict(preloads=len(refs),resolved=0,bootstrap=0,unavailable=0,
                           missing={},object_types=collections.Counter(),referenced_files=len(set(n for n,_ in refs)))
        for name,oid in refs:by_file[name].append((scene,oid))
    for i,(name,uses) in enumerate(sorted(by_file.items())):
        if name in BOOTSTRAP:
            for scene,_ in uses:result[scene]["bootstrap"]+=1
            continue
        src=serialized(name) if (name in PARTS or name in SUPPLIED) else None
        for scene,oid in uses:
            row=result[scene]
            if src and oid in src.objects:
                row["resolved"]+=1
                obj=src.objects[oid]
                row["object_types"][obj.type.name]+=1
                if scene==304 and obj.type.name=="Texture2D" and (name,oid) not in seen:
                    seen.add((name,oid))
                    tex=obj.read()
                    fmt=TextureFormat(tex.m_TextureFormat).name
                    w,h,count=tex.m_Width,tex.m_Height,tex.m_MipCount
                    assert w>0 and h>0 and 1<=count<=32
                    rgba=4*sum(max(1,w>>k)*max(1,h>>k) for k in range(count))
                    for cap,budget in budgets.items():
                        first=0
                        while first+1<count and max(w,h)>>first>cap:first+=1
                        budget["rgba8_bytes"]+=4*sum(max(1,w>>k)*max(1,h>>k) for k in range(first,count))
                        budget["textures_reduced"]+=int(first>0)
                    stream=tex.m_StreamData
                    if stream and stream.size:
                        key=normalize(stream.path)
                        size=stream.size
                        assert stream.offset>=0
                        group=external.setdefault(stream.path,dict(supplied=key in streams,count=0,source_bytes=0,rgba8_bytes=0,required_extent=0))
                        group["count"]+=1
                        group["source_bytes"]+=size
                        group["rgba8_bytes"]+=rgba
                        group["required_extent"]=max(group["required_extent"],stream.offset+size)
                        if key in streams:
                            path,sha=streams[key]
                            if key not in checked:
                                if digest(path)!=sha:raise RuntimeError("Invalid texture stream hash")
                                checked.add(key)
                            assert stream.offset+size<=path.stat().st_size
                    else:size=len(tex.image_data)
                    assert size>0
                    group=textures.setdefault(fmt,dict(count=0,source_bytes=0,rgba8_bytes=0))
                    group["count"]+=1
                    group["source_bytes"]+=size
                    group["rgba8_bytes"]+=rgba
            else:
                row["unavailable"]+=1
                row["missing"].setdefault(name,[]).append(oid)
        del src
        if i%10==0:gc.collect()
    for name,row in result.items():
        assert row["resolved"]+row["bootstrap"]+row["unavailable"]==row["preloads"]
        print("Scene",name,":",row["preloads"],"preloads,",row["resolved"],"objects verified,",
              row["bootstrap"],"bootstrap references not inspected,",row["unavailable"],"unresolved object IDs")
        if row["missing"]:print("Unresolved names:",list(row["missing"])[:14])
    result[304]["texture_formats"]=textures
    result[304]["hypothetical_mip_caps"]=budgets
    for cap,info in budgets.items():
        print(cap,"pixel cap",info["textures_reduced"],"textures reduced",info["rgba8_bytes"],"hypothetical bytes")
    result[304]["texture_streams"]=external
    for name,group in external.items():
        print(name,group["count"],"textures",group["source_bytes"],"bytes","verified" if group["supplied"] else "not supplied")
    result[304]["stream_files_checked"]=sorted(checked)
    result[304]["texture_note"]="RGBA8 with all mip levels is a hypothetical pixel footprint, not measured device memory."
    for fmt,t in textures.items():
        print(fmt,t["count"],"textures,",t["source_bytes"],"stored bytes,",t["rgba8_bytes"],"hypothetical RGBA8 bytes")
    dest=OUT/"managed/preloads-0165.json"
    report={"scope":"Direct PreloadData references only. Bootstrap files are counted by name. No game or driver execution.",
            "scenes":result}
    dest.write_text(json.dumps(report,indent=2),encoding="ascii")

if __name__=="__main__":main()
