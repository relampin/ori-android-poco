"""Do not mistake a different scene, a stale slot or a missing sample for a black input."""
from surface_pair import samples, compare
log="""Progress 3960 23 3500 0 0 pss=4096 gpu=[0, 1, 2, 3, 4, 8, 7]
Progress 4240 23 3777 0 0 pss=4096 gpu=[0, 1, 2, 3, 4, 8, 7]
Progress 5550 23 4801 0 0 pss=4096 gpu=[0, 1, 2, 3, 4, 303, 7]
"""
graphics="""ScenePS frame=4200 target=12 draw=1 digest=1234567890abcdef1234567890abcdef12345678 declared=5 bound=b cb=1 dest=1 sources=0=3,
FinalDraw frame=4200 slot=12 count=3 topology=4
FinalInput slot=0 frame=4200 size=1280x720 fmt=28 lit=0 different=0 alpha=0 samples=9216
FinalInput slot=1 frame=4200 size=1280x720 fmt=28 lit=9216 different=6 alpha=0 samples=9216
FinalOutput frame=4200 size=1280x720 fmt=28 lit=0 different=0 alpha=0 samples=9216
Coverage frame=4200 result=0 visible=1
PrePresent frame=4200 size=1280x720 fmt=28 lit=0 different=0 alpha=0 samples=9216
"""
a=samples(log,graphics)
assert 3400 in a and 3800 in a and a[3400]["scene"] is None
assert a[4200]["scene"]==8 and a[5500]["scene"] is None and a[6000]["scene"] is None
assert a[4200]["active_rgb"]=={0:0} and a[4200]["missing"]==[2]
assert a[4200]["output_rgb"]==0 and a[4200]["present_rgb"]==0
assert a[6000]["output_rgb"] is None
b=samples(log.replace(", 8,",", 5,"),graphics)
assert compare(a,b)==[] and compare(a,a)==[4200]
assert not compare(a,samples(log,graphics.replace("samples=9216","samples=0")))
assert samples(log,graphics.replace("declared=5","declared=f"))[4200]["active_rgb"]=={0:0,1:9216,3:None}
assert samples(log,graphics.replace("FinalDraw","Unknown"))[4200]["active_rgb"]=={}
multi=graphics.replace("PrePresent",graphics.split("PrePresent")[0].replace("draw=1","draw=2").replace("bound=b","bound=a")+"PrePresent")
m=samples(log,multi)[4200]
assert m["output_rgb"]==0 and len(m["screen_draws"])==2
assert m["screen_draws"][0]["active_rgb"]=={0:0} and m["screen_draws"][1]["missing"]==[0,2]
assert m["active_rgb"]=={} and m["missing"]==[0,2]
print("Paired samples require a common scene and valid readbacks. Stale and absent slots stay separate.")
