"""Simulated USB reconnection and partial records, without any device access."""
import tempfile
from pathlib import Path
from unittest.mock import patch
import poco_progress as p

with tempfile.TemporaryDirectory() as t,patch.object(p,"OUT",Path(t)):
    root=p.OUT/"managed"
    root.mkdir()
    (root/"last-usb-run.txt").write_text("0.15.3 9998")
    name="ori-progress-0.15.3-1797157819857-9998.csv"
    rows=p.HEADER+"\n0,0,0,4321,-1,0\n4000,7,5125,6400,0,0\n"
    assert p.parse_table(rows+"9000,")==rows
    assert not p.parse_table(rows+"x\ny")
    assert not p.parse_table("arbitrary text")
    def fake(*args):
        if args[1]=="ls":return "\n".join(["../"+name,"other.csv",name])
        if args[1]=="head":
            assert args[-1]=="/tests/"+name
            return rows
        if args[0]=="logcat":return "01-01 00:01:23.000 9998 9998 I OriNative: Progress 7 5125"
        if args[1]=="dumpsys":return "ApplicationExitInfo #0: pid=9998 uid=10330 process="+p.PACKAGE+" reason=3 (LOW_MEMORY)"
        raise AssertionError(args)
    p.collect(fake,"/tests/")
    assert (root/"device-runs"/name).read_text()==rows
    assert (root/"device-runs/apk-0.15.3-9998-exit.log").is_file()
    assert (root/"device-runs/apk-0.15.3-9998-OriNative.log").is_file()
    assert not (root/name).exists()
    print("Reconnection, name validation, partial row and per-app exit record passed")

gpu=p.GRAPHICS+"\n0,3,5100,4321,-1,0,2048,100,2048,0,25,-1,50,-1\n4000,99,5800,5000,0,0,512,450,2048,1536,200,304,136000,43\n"
assert p.parse_table(gpu+"5000,100,")==gpu
report=p.summarize(gpu)
assert report["requested_levels"]==[304]
assert report["peak_pss_kib"]==5000 and report["peak_vk_kib"]==2048
assert report["first_color_ms"]==4000 and report["gameplay_verified"] is False
assert p.parse_table(gpu.replace(",43",",577")) is None
assert p.parse_table(gpu.replace("0,3,5100","5000,3,5100")) is None
assert p.summarize(rows)["first_color_ms"] is None
print("Graphics CSV, peak allocation, color detection, legacy data and interrupted write passed")

mobile=p.MOBILE+"\n"+gpu.splitlines()[1]+",0,0\n"+gpu.splitlines()[2].replace(",99,",",4261,")+",3200000,3\n"
assert p.parse_table(mobile+"8000,4262,")==mobile
stats=p.summarize(mobile)
assert stats["bc7_blocks"]==3200000 and stats["keys_consumed"]==3
assert stats["passed_frame_4260"] and not stats["gameplay_verified"]
assert p.parse_table(mobile.replace(",43,",",577,")) is None
print("BC7 and consumed key metrics passed without inferring gameplay")

from poco_live import Progress,external_requests,frame_comparison
dx="PrePresent frame=4000 size=1080x544 fmt=28 lit=0 different=0 alpha=9216 samples=9216"
display="Surface 0 nonblack=0 frame=4000"
pairs=frame_comparison(dx+"\nPrePresent frame=4100 error=dead",display)
assert len(pairs["pairs"])==1 and not pairs["pre_present_lit_frames"] and pairs["readback_failures"]==1
target=dx.replace("PrePresent","DrawTarget")
log="\n".join((target,target.replace("lit=0","lit=9216"),target.replace("lit=0 different=0","lit=8 different=1")))
assert frame_comparison(log,display)["draw_targets"]=={4000:dict(count=3,lit=2,varied=1)}
assert not frame_comparison(dx,display.replace("4000","4100"))["pairs"]
assert not frame_comparison(dx,display.replace("Surface 0","Surface 2"))["pairs"]
assert frame_comparison(dx.replace("lit=0","lit=29"),display)["pre_present_lit_frames"]==[4000]
assert not frame_comparison(dx.replace("alpha=9216","alpha=9217"),display)["pairs"]
final="\n".join(["FinalDraw frame=4000 slot=12 count=6 topology=4",
                 dx.replace("PrePresent","FinalInput slot=0").replace("lit=0","lit=73"),
                 dx.replace("PrePresent","FinalInput slot=1").replace("4000","4001"),
                 dx.replace("PrePresent","FinalOutput"),
                 "Coverage frame=4000 result=0 visible=0"])
item=frame_comparison(final,display)["final_draws"][4000][0]
assert item["visible"] is False and set(item["inputs"])=={0} and item["inputs"][0]["rgb"]==73
assert item["output"]["rgb"]==0
assert frame_comparison(final.replace("result=0","result=1"),display)["final_draws"][4000][0]["visible"] is None
assert len(frame_comparison(final+"\n"+final,display)["final_draws"][4000])==2
print("Final pass input, output, unsuccessful query and repeated draws tested separately")
print("Direct3D-to-Android sample pairing and invalid readback rejection passed")
m=Progress()
a="I OriNative: Live 4260 47736 4451200 304 4096 0 0"
b=a+"\nI OriNative: Live 4270 47736 4100345 304 98304 3 48"
assert len(m.update(a))==1 and not m.seen_color and not m.passed
assert len(m.update(b))==3 and m.seen_color and m.passed
assert m.update(b)==[]
assert external_requests("open level304\nstat sharedassets99999.assets\nopen sharedassets5.assets")==[]
assert external_requests("open sharedassets99999.assets\nopen sharedassets99999.assets\nopen level1\nopen ../level7")==["sharedassets99999.assets","level1"]
assert external_requests("stat sharedassets99999.assets\nopen level304",op="stat")==["sharedassets99999.assets"]
assert external_requests("open sharedassets2.assets.resS\nopen sharedassets51.assets.resS\nopen sharedassets99999.resource")==["sharedassets99999.resource"]
print("Live USB progress, transition, color and requested files passed")

current=p.RUNTIME+"\n"+mobile.splitlines()[1]+",5,0\n"+mobile.splitlines()[2]+",6,48000\n"
assert p.parse_table(current+"9000,4,")==current
snap=p.summarize(current)
assert snap["game_audio_frames"]==48000 and snap["last_profile_generation"]==6 and not snap["profile_error"]
assert p.summarize(current.replace(",6,48000",",-1,-1"))["audio_error"]
m=Progress()
assert len(m.update("Runtime profile=1 audio_frames=0"))==2
assert len(m.update("Runtime profile=1 audio_frames=1"))==1
assert len(m.update("Runtime profile=1 audio_frames=48000"))==0
assert len(m.update("Runtime profile=-1 audio_frames=-1"))==2
print("Profile generations and audio samples remained distinct from gameplay and diagnostic sound")

with tempfile.TemporaryDirectory() as t,patch.object(p,"OUT",Path(t)):
    early="ori-progress-0.16.0-1797157819857-9977.csv"
    late="ori-progress-0.16.0-1797157939857-9988.csv"
    def metrics(*args):
        if args[1]=="ls":return late+"\n"+early
        if args[1]=="head":return current if args[-1].endswith(late) else current.replace(",6,48000",",4,0")
        raise AssertionError(args)
    previous=p.collect(metrics,"/tests/")
    assert previous["generation"]==6 and previous["source"]==late
    for origin,number,expected in [(1,6,"same"),(2,5,"older"),(0,0,"older"),(1,7,"newer")]:
        m=Progress(previous)
        line=f"Profile start={origin} generation={number}"
        assert len(m.update(line))==2 and not m.update(line)
        assert m.start["comparison"]==expected and not m.start["game_save_verified"]
        assert (m.start["source"]=="recovery")==bool(origin==2)
    m=Progress()
    assert m.update("Profile start=0 generation=0") and m.start["comparison"]=="unknown"
    print("New, matching, newer and recovered profiles compared across USB sessions")

m=Progress()
assert len(m.update(a))==1
assert not m.update(a.replace("4451200","4452224"))
assert len(m.update(a.replace("4451200","4483968")))==1
burst=gpu+gpu.splitlines()[2].replace("4000,99,5800,5000","8000,99,5800,9000")+"\n"
burst+=gpu.splitlines()[1].replace("0,3,5100","12000,102,5801")+"\n"
burst+=gpu.splitlines()[2].replace("4000,99,5800,5000","16000,222,5900,6000")+"\n"
summary=p.summarize(p.parse_table(burst))
windows=summary["level304_samples"]
assert len(windows)==2 and [s["samples"] for s in windows]==[2,1]
assert windows[0]["peak_pss_kib"]==9000 and windows[0]["peak_alloc_kib"]==512
assert windows[0]["first_frame"]==windows[0]["last_frame"]==99
assert windows[1]["peak_pss_kib"]==6000 and not summary["gameplay_verified"]
assert p.summarize(p.parse_table(burst.replace(",304,",",305,")))["level305_samples"]==windows
assert p.summarize(p.parse_table(burst.replace(",304,",",2,")))["level2_samples"]==windows
for level in (3,4,5,302,303,8,91):
    assert p.summarize(p.parse_table(burst.replace(",304,",f",{level},")))[f"level{level}_samples"]==windows
print("PSS changes and independent samples for levels 304, 305, 2, 3, 4, 5, 302, 303, 8 and dynamic level IDs passed")

with tempfile.TemporaryDirectory() as t:
    file=Path(t)/"app.log"
    p.preserve_log(file,["a","a","b","c"])
    p.preserve_log(file,["b","c"])
    p.preserve_log(file,["c","d","e"])
    p.preserve_log(file,["d","e"])
    p.preserve_log(file,[])
    assert file.read_text().splitlines()==["a","a","b","c","d","e"]
    print("Rolling Android log retained earlier events without duplicating repeated polls")
