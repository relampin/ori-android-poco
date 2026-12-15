"""Check that ARM64 paths and immutable Android input slots have the same indices."""
import re
from managed_inputs import OPTIONAL, GAME, SUPPLIED, LEVEL70_INPUTS, digest
from boot import SRC
from scene_bundle import manifest

native=(SRC/"files.h").read_text(encoding="utf8").split("scene_paths[SCENE_COUNT]={",1)[1].split("};",1)[0]
paths=[]
for row in native.splitlines():
    if not row.strip():continue
    if row.strip().startswith("NULL,"):
        paths.append("shared307.bin")
    else:
        path=row.split('"')[1].replace("\\\\","/")
        assert path.startswith("c:/games/oriwotw_data/")
        leaf=path[len("c:/games/oriwotw_data/"):]
        assert 0<len(leaf)<64 and leaf.isascii() and "/" not in leaf
        paths.append(leaf)
count=int(re.search(r"#define SCENE_COUNT (\d+)",(SRC/"scene.h").read_text())[1])
assert count==len(OPTIONAL)==len(paths),(count,len(OPTIONAL),len(paths))
assert list(map(str.lower,OPTIONAL))==paths
assert len(set(paths))==count
assert not set(paths).intersection(n.lower() for n,*_ in manifest())
assert set(["level288","level288.resS","level296","level296.resS","sharedassets10.assets","sharedassets101.assets","sharedassets129.assets","sharedassets266.assets","sharedassets276.assets","sharedassets281.assets.resS","sharedassets288.assets","sharedassets288.assets.resS","sharedassets296.assets.resS","sharedassets266.assets.resS"]) <= set(OPTIONAL)
from managed_inputs import POST_INPUTS, MESH_STREAMS, NEXT_SWAMP_INPUTS, decode_scene_stats
assert len(MESH_STREAMS)==len(set(MESH_STREAMS))==48
assert all(f"sharedassets{i}.assets.resS" in MESH_STREAMS for i in (36,42,44,47,78,243,267,290))
assert OPTIONAL[73:121]==MESH_STREAMS
assert len(NEXT_SWAMP_INPUTS)==38 and OPTIONAL[121:159]==NEXT_SWAMP_INPUTS
assert {"level301","level299","sharedassets71.assets","sharedassets291.assets"}<=set(NEXT_SWAMP_INPUTS)
for size in (59,63,64,72,126,127,count):
    expected_bits={0, size-1, *(i for i in [61,62,63,64,71,125,126] if i<size)}
    words=[0]*((size+62)//63)
    for i in expected_bits:words[i//63]|=1<<(i%63)
    counters=list(range(size))
    assert decode_scene_stats([1,2,3,4,*words,*counters],size)==[1,2,3,4,sum(1<<i for i in expected_bits),*counters]
for bad in ([0]*77,[0]*4+[-1,0]+[0]*72,[0]*4+[0,512]+[0]*72):
    try:decode_scene_stats(bad,72)
    except ValueError:pass
    else:raise AssertionError("Invalid mask or size accepted")
for name in LEVEL70_INPUTS+POST_INPUTS+MESH_STREAMS+NEXT_SWAMP_INPUTS:
    path,sha=SUPPLIED[name]
    assert name in OPTIONAL and digest(GAME/path)==sha,name
print(f"{count} read-only Android slots match the ARM64 paths. All {len(POST_INPUTS)+len(MESH_STREAMS)+len(NEXT_SWAMP_INPUTS)} post-prologue inputs verified.")
