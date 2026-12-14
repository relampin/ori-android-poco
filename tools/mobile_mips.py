"""Select existing lower mip levels only in validated, user-supplied assets."""
import hashlib,io,json,struct
from audit_preloads import serialized,references,UnityPy,PARTS
from managed_inputs import SUPPLIED,GAME,OPTIONAL,digest,ATLAS_STREAMS,LEVEL1_STREAM,LEVEL70_STREAMS,POST_STREAMS
from scene_bundle import PACK,PACK_SHA
from build import OUT

LIMIT=512
LEVEL70_FILES=tuple(n.removesuffix(".resS") for n in LEVEL70_STREAMS)
POST_FILES=tuple(n.removesuffix(".resS") for n in POST_STREAMS)
FILES=("sharedassets0.assets","resources.assets")+tuple(n.removesuffix(".resS") for n in ATLAS_STREAMS+LEVEL1_STREAM+["sharedassets3.assets.resS","sharedassets24.assets.resS","sharedassets6.assets.resS","sharedassets7.assets.resS"])+LEVEL70_FILES+POST_FILES

def location(name):
    if name in PARTS:
        start,size,sha=PARTS[name]
        return OPTIONAL.index("shared307.bin"),PACK,start,size,sha
    rel,sha=SUPPLIED[name]
    path=GAME/rel
    return OPTIONAL.index(name),path,0,path.stat().st_size,sha

def metadata(name):
    _,path,start,size,sha=location(name)
    with path.open("rb") as f:
        f.seek(start)
        data=f.read(size)
    if len(data)!=size or hashlib.sha256(data).hexdigest()!=sha:raise ValueError("Metadata discrepancy")
    return data

def mip_size(w,h,fmt):
    return ((w+3)//4)*((h+3)//4)*{10:8,12:16,25:16}[fmt]

def fields(tex):
    stream=tex.m_StreamData
    return (tex.m_Width,tex.m_Height,tex.m_CompleteImageSize,tex.m_TextureFormat,
            tex.m_MipCount,stream.offset,stream.size)

def generate(folder):
    if not set(LEVEL70_FILES+POST_FILES)<=(PARTS.keys() | SUPPLIED.keys()) or not set(LEVEL70_STREAMS+POST_STREAMS)<=SUPPLIED.keys():
        raise ValueError("Missing scene metadata or supplied stream")
    refs=set(references("sharedassets304.assets"))
    later=set(references("sharedassets305.assets")) | set(references("sharedassets2.assets"))
    third=set(references("sharedassets3.assets"))-later-refs
    menu=(set(references("sharedassets4.assets"))|set(references("sharedassets5.assets")))-later-third-refs
    ui=(set(references("sharedassets302.assets"))|set(references("sharedassets303.assets")))-later-third-menu-refs
    # The scene requests sharedassets24 during loading, outside its PreloadData list.
    scene24=serialized("sharedassets24.assets")
    ui.update(("sharedassets24.assets",k) for k,o in scene24.objects.items() if o.type.name=="Texture2D")
    del scene24
    later.update(ui)
    later.update(menu)
    later.update(third)
    later.difference_update(refs)
    # Scene 8 also opens two streamed atlas sets outside its preload list.
    start8=set(references("sharedassets8.assets"))
    for atlas in ("sharedassets6.assets","sharedassets7.assets"):
        scene=serialized(atlas)
        start8.update((atlas,k) for k,o in scene.objects.items() if o.type.name=="Texture2D")
        del scene
    start8.difference_update(refs,later)
    later.update(start8)
    if digest(PACK)!=PACK_SHA:raise ValueError("Archive mismatch")
    report=[]
    rows=[]
    for name in FILES:
        src=serialized(name)
        index,_,origin,_,_=location(name)
        raw=bytearray(metadata(name))
        stream_name=name+".resS"
        stream_path,stream_sha=SUPPLIED[stream_name]
        stream=GAME/stream_path
        if digest(stream)!=stream_sha:raise ValueError("Texture stream mismatch")
        expected={}
        # Keep textures with just one level untouched. No generated or resampled data.
        selected={k for n,k in refs if n==name}
        # Limit the new scene to its supplied streams, including atlases outside PreloadData.
        candidates=src.objects if name in LEVEL70_FILES+POST_FILES else (k for n,k in later if n==name)
        for k in candidates:
            if src.objects[k].type.name!="Texture2D":continue
            t=src.objects[k].read()
            if (t.m_StreamData.size and max(t.m_Width,t.m_Height)>LIMIT and
                t.m_MipCount>1 and t.m_TextureFormat in (10,12,25)):selected.add(k)
        for oid in sorted(selected):
            obj=src.objects[oid]
            if obj.type.name!="Texture2D":raise ValueError("Unexpected preload type")
            tex=obj.read()
            w,h,total,fmt,n,offset,size=fields(tex)
            if (tex.image_data or tex.m_ImageCount!=1 or tex.m_StreamData.path!=stream_name
                or n<1 or n>32 or fmt not in (10,12,25) or size!=total or offset+size>stream.stat().st_size):
                raise ValueError("Unexpected streamed texture")
            sizes=[mip_size(max(1,w>>k),max(1,h>>k),fmt) for k in range(n)]
            if sum(sizes)!=size:raise ValueError("Unexpected texture extent")
            limit=LIMIT
            skip=0
            while skip+1<n and (max(w,h)>>skip)>limit:skip+=1
            width,height=max(1,w>>skip),max(1,h>>skip)
            length=sum(sizes[skip:])
            start=offset+sum(sizes[:skip])
            if start+length!=offset+size or max(width,height)>limit:raise ValueError("Invalid mip selection")
            after=(width,height,length,fmt,n-skip,start,length)
            report.append(dict(file=name,id=oid,stage='296/288' if name in POST_FILES else '70' if name in LEVEL70_FILES else '304' if (name,oid) in refs else '3' if (name,oid) in third else '4/5' if (name,oid) in menu else '302/303' if (name,oid) in ui else '8' if (name,oid) in start8 else '305/2',original=[w,h],mobile=[width,height],skip=skip,
                               before_bytes=size,after_bytes=length,
                               rgba8_bytes=sum(max(1,width>>k)*max(1,height>>k)*4 for k in range(n-skip))))
            if not skip:continue
            blob=obj.get_raw_data()
            # Match complete field groups rather than depending on string lengths.
            head=struct.pack("<5I",w,h,total,fmt,n)
            tail=struct.pack("<3I",offset,size,len(stream_name))+stream_name.encode("ascii")
            if blob.count(head)!=1 or blob.count(tail)!=1:raise ValueError("Unexpected object layout")
            pos=obj.byte_start
            base=pos+blob.index(head)
            data=pos+blob.index(tail)
            if base+20>data:raise ValueError("Overlapping fields")
            edits=((base,w,width),(base+4,h,height),(base+8,total,length),
                   (base+16,n,n-skip),(data,offset,start),(data+4,size,length))
            for at,old,new in edits:
                if at%4 or struct.unpack_from("<I",raw,at)[0]!=old:raise ValueError("Invalid field")
                rows.append((index,origin+at,old,new))
                struct.pack_into("<I",raw,at,new)
            expected[oid]=after
        parsed=UnityPy.Environment().load_file(io.BytesIO(bytes(raw)),name=name)
        if len(parsed.objects)!=len(src.objects) or any(
                fields(parsed.objects[k].read())!=after for k,after in expected.items()):
            raise ValueError("Edited metadata did not round-trip")
        print(name,len(expected),"mip selections verified")
    if len(report)!=350 or len(rows)!=2094 or len({(i,a) for i,a,_,_ in rows})!=len(rows):
        raise ValueError("Unexpected preload set")
    content="".join("{%d,%du,%du,%du},\n"%r for r in sorted(rows))
    (folder/"mip_selection.inc").write_text(content,encoding="ascii")
    result=dict(limit=LIMIT,preload_limit=LIMIT,atlas_count=len(report),reduced=len(rows)//6,edits=len(rows),
                before_bytes=sum(t["before_bytes"] for t in report),
                after_bytes=sum(t["after_bytes"] for t in report),
                rgba8_bytes=sum(t["rgba8_bytes"] for t in report),textures=report)
    (OUT/"managed/mip-selection-0218.json").write_text(json.dumps(result,indent=2),encoding="ascii")
    print("Compressed input bytes before and after:",result["before_bytes"],result["after_bytes"])
    return rows

if __name__=="__main__":generate(OUT/"managed/apk")
