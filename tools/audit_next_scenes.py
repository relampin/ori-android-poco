"""Direct preload and texture dependencies for supplied scenes."""
import collections, json, gc
from audit_preloads import GAME, OUT, PARTS, SUPPLIED, BOOTSTRAP, references, serialized, normalize

def scan(scenes):
    by_file=collections.defaultdict(list)
    data={}
    for scene in scenes:
        refs=references("sharedassets%d.assets"%scene)
        data[scene]=dict(total=len(refs),resolved=0,bootstrap=0,missing=collections.Counter(),
                         missing_streams=collections.Counter(),textures=collections.Counter())
        for name,oid in refs:by_file[name].append((scene,oid))
    available={n.lower():GAME/path for n,(path,_) in SUPPLIED.items()}
    streams={}
    seen=set()
    for i,(name,uses) in enumerate(sorted(by_file.items())):
        src=serialized(name) if name in PARTS or name in SUPPLIED else None
        for scene,oid in uses:
            row=data[scene]
            if name in BOOTSTRAP:row["bootstrap"]+=1
            elif src is None or oid not in src.objects:row["missing"][name]+=1
            else:
                row["resolved"]+=1
                obj=src.objects[oid]
                if obj.type.name=="Texture2D":
                    stream=obj.read().m_StreamData
                    if stream and stream.size:
                        row["textures"][stream.path]+=1
                        key=normalize(stream.path)
                        if key not in available:row["missing_streams"][stream.path]+=1
                        if (name,oid) in seen:continue
                        seen.add((name,oid))
                        rec=streams.setdefault(stream.path,dict(distinct_textures=0,source_bytes=0,required_extent=0,supplied=key in available))
                        end=stream.offset+stream.size
                        if stream.offset<0 or stream.size<=0 or (key in available and end>available[key].stat().st_size):
                            raise ValueError("Invalid texture extent in "+name)
                        rec["distinct_textures"]+=1
                        rec["source_bytes"]+=stream.size
                        rec["required_extent"]=max(rec["required_extent"],end)
        del src
        if i%10==0:gc.collect()
    for scene,row in data.items():
        assert row["resolved"]+sum(row["missing"].values())+row["bootstrap"]==row["total"]
        print(scene,row["total"],"preload references, unavailable",dict(row["missing"]),"unavailable texture data",dict(row["missing_streams"]))
    return data,streams

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--menu",action="store_true",help="Audit the menu scene and scenes 4 and 5")
    group.add_argument("--scene3",action="store_true",help="Inspect direct references from the supplied sharedassets3.assets")
    group.add_argument("--ui",action="store_true",help="Inspect direct references from sharedassets302 and sharedassets303")
    group.add_argument("--post-prologue",action="store_true",help="Audit scenes 296 and 288 after the prologue")
    args=parser.parse_args()
    data,streams=scan([296,288] if args.post_prologue else [302,303] if args.ui else [3,4,5] if args.menu else [3] if args.scene3 else [305,2])
    name="audit-218-complete.json" if args.post_prologue else "ui-0196.json" if args.ui else "menu-0194.json" if args.menu else "preload3-0189.json" if args.scene3 else "next-preloads-0170.json"
    report=dict(scope="Preload references, including direct Texture2D streams of available objects only. Runtime use is not assumed.",scenes=data,texture_streams=streams)
    (OUT/"managed"/name).write_text(json.dumps(report,indent=2),encoding="ascii")
