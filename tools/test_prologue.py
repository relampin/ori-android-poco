"""Offline checks for the ADB-only prologue route, with no game data."""
from pathlib import Path
from tempfile import TemporaryDirectory
from poco_progress import save_probe_logs
from poco_live import prologue_result

line="12-14 19:34:00.100 11011 11012 I OriAssets: "
logs="\n".join(line+x for x in ("open level8","open level70","stat level296","stat level288","open level288.resS","open level288","open level288","open sharedassets999.assets.resS"))
with TemporaryDirectory() as d:
    prefix=Path(d)
    save_probe_logs(prefix,"0.20.18-prologue","11011",logs)
    events=(prefix/"surface-0.20.18-prologue-11011-OriAssets.log").read_text()
    try:save_probe_logs(prefix,"0.20.18-prologue/invalid","11011",logs)
    except ValueError:pass
    else:raise AssertionError("invalid run")
keys="\n".join(f"RouteKey {i} {5650+i*150} {8 if i<4 else 70} {k}" for i,k in enumerate([13]*4+[27,40,13]))
progress="Progress 7480 100 7420 7200 7100 pss=1234 gpu=[1, 2, 3, 4, 5, 288, 7, 8, 7]"
def run(data,keys=keys,progress=progress):
    return prologue_result(keys+"\n"+progress,data)
a=run(events)
assert a["commands_consumed"] and not a["gameplay_verified"]
assert a["level_open_requests_after_70"]==[288] and a["levels_checked_only"]==[296]
assert a["unregistered_opens"]==["sharedassets999.assets.resS"]
assert not a["both_levels_requested"]
assert run(events+"\n"+line+"open level296")["both_levels_requested"]
assert not run(events,keys[:-2])["commands_consumed"]
assert not run(events,progress=progress.replace(", 7]",", 6]"))["commands_consumed"]
assert not run(events.replace("open level70","stat level70"))["level_open_requests_after_70"]
print("Route keys, incomplete probes, stat/open separation, distinct levels and isolated log names passed")
