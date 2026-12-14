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
        paths.append(row.split('"')[1].split("\\")[-1])
count=int(re.search(r"#define SCENE_COUNT (\d+)",(SRC/"scene.h").read_text())[1])
assert count==len(OPTIONAL)==len(paths)<=63,(count,len(OPTIONAL),len(paths))
assert list(map(str.lower,OPTIONAL))==paths
assert len(set(paths))==count
assert not set(paths).intersection(n.lower() for n,*_ in manifest())
for name in LEVEL70_INPUTS:
    path,sha=SUPPLIED[name]
    assert name in OPTIONAL and digest(GAME/path)==sha,name
print(f"{count} read-only Android slots match the ARM64 paths. All {len(LEVEL70_INPUTS)} new scene 70 inputs verified.")
