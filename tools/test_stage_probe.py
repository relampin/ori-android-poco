"""Validate stage selection against actual shader metadata and preserve incomplete readings."""
import json
from pathlib import Path
from stage_probe import summarize, focus, bindings, full_frames
raw="""
StageInput target=36 draw=1 slot=0 rt=1 mips=1 frame=4200 size=1280x720 fmt=26 lit=300 different=100 alpha=0 samples=9216
StageInput target=36 draw=1 slot=1 rt=1 mips=1 frame=4200 fmt=39 skipped=80004001
StageAfter target=36 draw=1 frame=4200 size=1280x720 fmt=26 lit=0 different=0 alpha=0 samples=9216
StageInput target=37 draw=1 slot=0 rt=1 mips=1 frame=4200 size=1280x720 fmt=26 lit=0 different=1 alpha=0 samples=9216
StageAfter target=36 draw=1 frame=6000 size=1280x720 fmt=26 lit=0 different=0 alpha=0 samples=0
StageCB frame=4200 target=82 draw=1 slot=1 bytes=640 nonzero=14 rgb=1 alpha=0
"""
results=summarize(raw)
assert results[4200]["36.1"]=={"inputs":{0:300,1:None},"after":0}
assert results[4200]["37.1"]["inputs"][0] is None
assert results[6000]["36.1"]["after"] is None
assert results[4200]["82.1"]["cb"]["alpha"]==0
assert not summarize("StageAfter target=36 draw=1")
experiment=summarize("""
BlurUV frame=4200 target=36 draw=1 maxX=15 maxY=15 scaleX=7 scaleY=7 invalid=0
StageRange frame=4200 target=36 draw=1 slot=0 start=0 count=16 bytes=256
FullRGB frame=4200 phase=StageAfter target=36 draw=1 pixels=100 lit=0 inside=90 litInside=0 brightInside=0 invalid=0
FullRGB frame=4200 phase=StageRelay target=36 draw=1 pixels=100 lit=23 inside=90 litInside=17 brightInside=16 invalid=0
ProbeRelay frame=4200 target=36 draw=1 slot=0 submitted=1
""")[4200]["36.1"]
assert experiment["full"]["after"]["lit"]==0 and experiment["full"]["relay"]["lit"]==23
assert experiment["uv"]["maxX"]==15 and experiment["range"]["bytes"]==256
assert experiment["experiment"]==dict(slot=0,submitted=1)
pixel="1"*40
vertex="2"*40
markers=f"""
VkInputs ps={pixel} vs={vertex} stage=PS undefinedInputs=1f
VkInputs ps={pixel} vs={vertex} stage=VS undefinedInputs=0
VkDescriptors ps={pixel} vs={vertex} total=9 missing=1 psMissingSrv=4 psMissingSampler=0 psMissingCb=0 vsMissingSrv=0 vsMissingSampler=0 vsMissingCb=0
FullRGB frame=4200 phase=StageAfter target=36 draw=1 pixels=921600 lit=6 inside=662904 litInside=5 brightInside=0 invalid=2
FullRGB frame=4200 phase=StageBefore target=36 draw=1 pixels=921600 lit=0 inside=662904 litInside=0 brightInside=0 invalid=0
FullRGB frame=4200 phase=PrePresent pixels=921600 lit=0 inside=921600 litInside=0 brightInside=0 invalid=0
FullRGB frame=5500 phase=PrePresent pixels=0 lit=0 inside=0 litInside=0 brightInside=0 invalid=0
"""
assert bindings(markers)[pixel][vertex]["PS"]==[31]
assert bindings(markers)[pixel][vertex]["descriptors"][0]["psMissingSrv"]==4
assert bindings(markers.split("VkDescriptors")[0])[pixel][vertex]["descriptors"]==[]
assert summarize(markers)[4200]["36.1"]["full"]["after"]["lit"]==6
assert summarize(markers)[4200]["36.1"]["full"]["before"]["lit"]==0
assert full_frames(markers)[4200]["PrePresent"][0]["lit"]==0
assert 5500 not in full_frames(markers)
assert not full_frames(markers.replace("litInside=0","litInside=2").replace("litInside=5","litInside=66"))
roi=summarize("""
Region StageBefore target=36 draw=1 frame=4200 viewport=0,0,1023,648 inside=6630 litIn=302 invalid11=0
StageBefore target=36 draw=1 frame=4200 size=1280x720 fmt=26 lit=309 different=100 alpha=0 samples=9216
Region StageInput target=36 draw=1 slot=0 rt=1 mips=1 frame=4200 viewport=0,0,1023,648 inside=6630 litIn=201 invalid11=9
Region StageAfter target=36 draw=1 frame=4200 viewport=0,0,1023,648 inside=10 litIn=201 invalid11=9
""")[4200]["36.1"]
assert roi["before"]==309 and roi["region"]["before"]["lit"]==302
assert roi["region"]["input0"]["invalid11"]==9 and "after" not in roi["region"]
assert not roi["inputs"]
p=Path(__file__).resolve().parents[1]/"build/managed/device-runs/surface-0.20.9-8487-OriTextures.programs.json"
if p.exists():
    selected=focus(json.loads(p.read_text()))
    assert any(key.startswith("397ffb") and value==(1,400) for key,value in selected.items())
    assert any(key.startswith("3fdccb") and value==(0,128) for key,value in selected.items())
assert not focus({"f"*40:[{"shader":"unknown","constants":{}}]})
print("Material fields matched by shader ID. Missing, invalid and black samples stay separate.")
