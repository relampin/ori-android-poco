from render_metrics import summarize
data=summarize("""
Pipelines frame=5500 ready=301 invalid=0 failed=0
DiscardStats frame=5500 requested=20 retained=0
SceneDraw frame=5500 target=27 draw=1 slot=12 count=48 result=0 visible=1
SceneDraw frame=5500 target=27 draw=3 slot=12 count=32 result=1 visible=-1
SceneDraw frame=5500 target=27 draw=16 slot=12 count=16 result=0 visible=0
ShaderInput target=17 draw=1 slot=0 rt=0 mips=3 frame=5500 size=16x16 fmt=28 lit=23 different=23 alpha=33 samples=9216
ShaderInput target=17 draw=1 slot=1 rt=0 mips=3 frame=5500 fmt=7 skipped=80004001
ShaderInput target=17 draw=1 slot=2 rt=1 mips=1 frame=5500 size=1x1 fmt=28 lit=0 different=0 alpha=0 samples=9216
ShaderInput target=17 draw=1 slot=3 rt=1 mips=1 frame=5500 size=1x1 fmt=28 lit=0 different=1 alpha=0 samples=9216
Pipelines frame=6000 ready=312 invalid=1 failed=2
DiscardStats frame=6000 requested=32 retained=8
ShaderInput target=14 draw=1 slot=0 rt=0 mips=1 frame=6000 size=8x8 fmt=28 lit=9216 different=0 alpha=0 samples=9216
""")
assert data[5500]["source"]==dict(black=0,uniform=0,varied=1,unknown=1)
assert data[5500]["rendered"]==dict(black=1,uniform=0,varied=0,unknown=1)
assert data[5500]["draws"]==dict(visible=1,hidden=1,unknown=1)
assert data[6000]["pipelines"]==dict(ready=312,invalid=1,failed=2)
assert data[6000]["discards"]==dict(calls=32,retained=8)
assert data[6000]["source"]["uniform"]==1 and "draws" not in data[6000]
assert not summarize("SceneDraw frame=1\nPipelines frame=2 ready=35")
print("Invalid, absent and pending measurements are separate from black or hidden samples.")

line="ScenePS frame=6000 target=17 draw=4 digest=943426b3fc834aee2aee65819e3e32eba35a0c29 declared=7 bound=807"

# Only a sampled earlier writer in the same frame can be a candidate producer.
trace=summarize("\n".join([
    line.replace("target=17","target=12")+" cb=1 dest=4 sources=0=2,1=3,2=5,",
    line.replace("target=17","target=15")+" cb=1 dest=4 sources=0=2,1=3,2=5,",
    line+" cb=1 dest=9 sources=0=4,1=6,2=0,11=4,",
    line.replace("frame=6000","frame=7000")+" cb=1 dest=9 sources=0=4,1=6,2=0,",
]))
r=trace[6000]["programs"][-1]
assert r.get("dest")==9 and r.get("sources")=={0:4,1:6}, "Resource IDs absent or include stale bindings"
assert r.get("previous_sampled_writers")=={0:{"target":15,"draw":4}}
assert trace[7000]["programs"][0]["previous_sampled_writers"]=={}
print("Sampled writer tracking ignores stale bindings, missing IDs and previous frames.")
