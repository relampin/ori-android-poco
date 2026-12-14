"""Ensure the offline match reports declared slots only for the exact shader variant."""
from pathlib import Path
import render_metrics as render

# This variant declares only three inputs. A leftover binding of slot 11 belongs to a different draw.
key="943426b3fc834aee2aee65819e3e32eba35a0c29"
line=f"ScenePS frame=6000 target=17 draw=4 digest={key} declared=7 bound=807"
stats=render.summarize(line)
assert 6000 in stats and "programs" in stats[6000], "Missing actual pixel shader bindings"
actual=stats[6000]["programs"][0]
assert actual["active"]==[0,1,2] and actual["stale"]==[11] and actual["missing"]==[]
assert actual["digest"]==key and actual["target"]==17 and actual["draw"]==4
incomplete=render.summarize(line.replace("bound=807","bound=1"))[6000]["programs"][0]
assert incomplete["missing"]==[1,2] and incomplete["active"]==[0]
assert not render.summarize(line.replace(key,"?"))
from shader_slots import match
entries=match({key,"f"*40},["resources.assets"])
assert set(entries)=={key}
row=next(x for x in entries[key] if x["shader"]=="Hidden/Uber Sein Post Processing")
assert row["slots"]=={0:"_DistortTex",1:"_MainTex",2:"_ColorBuffer"}
assert row["constants"][0][128]=="_Intensity"
blur="002aa93eaa7e2922ffaa18c96d995a1f6eace4f9"
entries=match({blur},["globalgamemanagers.assets"])
row=next(x for x in entries[blur] if x["shader"]=="Hidden/DiskBlurTri")
assert row["slots"]=={0:"_MainTex",1:"_AlphaTex",2:"_AlphaTexHiRes"}
assert row["constants"][0][96]=="_UVMaxRegion" and row["constants"][0][112]=="_UVScale"
print("Declared and stale bindings separated. Postprocess variant identified, unknown hash left unresolved.")
