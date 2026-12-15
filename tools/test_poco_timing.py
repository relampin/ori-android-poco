"""Check frame windows and UID work without a phone."""
from poco_timing import report,idle_window

native="""12-14 23:59:45.500 100 100 I OriNative: Live 100 47874 10 8 5 0 576
12-14 23:59:59.500 100 100 I OriNative: Live 260 47874 20 8 5 0 576
12-15 00:00:15.500 100 100 I OriNative: Live 400 47874 30 8 5 0 576"""
graphics="""PresentTiming frame=120 samples=119 presentUs=999999 presentCpuUs=23 outsideUs=45 outsideCpuUs=46 syncMin=0 syncMax=1 inspect=0
PresentTiming frame=240 samples=120 presentUs=22000 presentCpuUs=6000 outsideUs=67000 outsideCpuUs=62000 syncMin=0 syncMax=0 inspect=0
PresentTiming frame=360 samples=120 presentUs=26000 presentCpuUs=6100 outsideUs=69000 outsideCpuUs=64000 syncMin=0 syncMax=0 inspect=0
PresentTiming frame=480 samples=120 presentUs=99000 presentCpuUs=15 outsideUs=85 outsideCpuUs=64 syncMin=0 syncMax=0 inspect=1"""
cost="CpuCost frame=240 frames=120 eh=322 skipped=3 ehCpuUs=24000 sleeps=2 interrupted=0 sleepUs=12000 requestedUs=10000"
gpu=[dict(frame=f,pid=100,uid=10330,uptime_ms=f*100,active_ns=f*30_000_000,errors=0) for f in [1,100,400,500]]
r=report(native,graphics,cost,gpu,100,100,400)
assert not r["actor_probe_enabled"] and not r["inspection_enabled"]
probe="12-14 23:59:57.500 100 123 I OriTextures: ActorWindow frame=200 indexed=800"
with_probe=report(native,graphics+"\n"+probe,cost,gpu,100,100,400)
assert with_probe["actor_probe_enabled"] and with_probe["inspection_enabled"]
different=report(native,graphics+"\n"+probe.replace("100 123","101 123"),cost,gpu,100,100,400)
assert not different["actor_probe_enabled"] and not different["inspection_enabled"]
assert r["mean_fps"]==10 and r["gpu_work"]["gpu_active_percent"]==30
assert r["present_ms"]==24 and r["outside_cpu_ms"]==63 and r["samples"]==240
assert r["eh_cpu_ms_per_frame"]==0.2 and r["eh_skipped"]==3
assert r["sleep_ms_per_frame"]==0.1 and r["cpu_cost_frames"]==120
assert "gpu_work" not in report(native,graphics,cost,[],100,100,400)
for args in [(native,graphics,cost,gpu,200,100,400),
             (native,graphics,cost,gpu,100,101,200),
             (native,graphics+"\n"+graphics,cost,gpu,100,100,400),
             (native.replace("20 8","20 7"),graphics,cost,gpu,100,100,400)]:
    try:report(*args)
    except ValueError:pass
    else:raise AssertionError("Invalid window accepted")
visible="12-14 23:59:45.400 100 222 I OriNative: Surface 0 nonblack=560 frame=99\n"
assert idle_window(visible+native,100,99,400,30)==(100,400,0)
with_touch=native.replace(" 5 0 576"," 5 1 576",1)
assert idle_window(visible+with_touch,100,99,400,16)==(260,400,0)
black="12-14 23:59:58.700 100 222 I OriNative: Surface 0 nonblack=0 frame=199\n"
for text in (native,visible.replace("100 222","101 222")+native,visible+with_touch,
             visible+native.replace("12-14 23:59:59",black+"12-14 23:59:59"),
             visible+native.replace("20 8","20 7")):
    try:idle_window(text,100,99,400,30)
    except ValueError:pass
    else:raise AssertionError("Invalid idle interval accepted")
print("Midnight, stable scene, idle inputs, black frames, PID isolation and presentation windows passed")
