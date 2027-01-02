"""SurfaceFlinger A/B measurement for the explicit PGO comparison."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
from threading import Event
import time

from phone_test import device
from poco_buffers import capture
from poco_frames import collect, interval_stats, PACKAGE, PENDING
from poco_resources import pool_size, validate, check_spawn_inputs
from poco_route import guard
from poco_workers import rows

ORDER = (1, 0, 1, 1, 0, 1, 0, 0, 1)  # one warm-up, ABBA, BAAB
SIZES = {720: "1280x720", 1080: "1920x1080"}


def menu_keys(log, pid, *, at_menu=False):
    """Count commands relative to a stable title screen before loading a save."""
    held = None
    baseline = []
    completed = False
    for _, msg in rows(log,pid,"OriNative"):
        if msg.startswith("PgoRest begin "):
            if held is not None or completed:
                raise ValueError("Repeated title pause")
            held = int(msg.split("frame=")[1])
        elif msg.startswith("PgoRest end "):
            if held is None or not msg.startswith(f"PgoRest end frame={held} "):
                raise ValueError("Unmatched title pause")
            held,completed = None,True
        elif held is not None and msg.startswith("Live "):
            match = re.fullmatch(r"Live (\d+) \d+ \d+ 8 \d+ (\d+) \d+",msg)
            if not match or int(match[1]) != held-1:
                raise ValueError("Unexpected state while paused at title")
            baseline.append(int(match[2]))
    if held is not None or len(set(baseline))>1:
        raise ValueError("Inputs changed during title pause")
    before = baseline[0] if baseline else 0
    if before and len(baseline)<3:
        raise ValueError("Insufficient title evidence for nonzero baseline")
    if at_menu:
        # A key already pressed before the pause may advance past the title.
        # Require explicit confirmation of the screen, never fit the expected
        # baseline to the key count observed later in the gameplay windows.
        if not before or not completed:
            raise ValueError("No prior title input for a menu start")
        return before+3
    return before+4


def startup_summary(native, tid, height, *, required=False):
    """Verify that any skipped presentation is confined to early loading."""
    markers = [(i, t, msg) for i, (t, msg) in enumerate(native)
               if msg.startswith("StartupPresent ")]
    if not markers and not required:
        return None
    rest = [i for i, (t, msg) in enumerate(native)
            if t == tid and msg.startswith("PgoRest begin ")]
    if (height != 1080 or len(markers) != 2 or len(rest) != 1
            or markers[-1][0] >= rest[0] or any(t != tid for _, t, _ in markers)):
        raise ValueError("Missing or misplaced startup presentation evidence")
    pattern = r"StartupPresent scene=(-?\d+) shown=(\d+) shaders=(\d+) tests=(\d+) done=([01])"
    parsed = [re.fullmatch(pattern, msg) for _, _, msg in markers]
    if not all(parsed):
        raise ValueError("Malformed startup presentation evidence")
    begin, end = [tuple(map(int, m.groups())) for m in parsed]
    if (begin[0] != 307 or min(begin[1:3]) < 1 or begin[3:] != (1, 0)
            or end[0] == 307 or end[4] != 1 or end[2] < begin[2]
            or not 1 <= end[3] <= end[1]-begin[1]+1):
        raise ValueError("Inconsistent startup presentation evidence")
    return dict(first_shown=begin[1], end_shown=end[1], exit_scene=end[0], tests=end[3])


def screen_summary(native, pid, tid, height):
    events = [(i, t, s) for i, (t, s) in enumerate(native) if s.startswith("ScreenRest ")]
    swaps = [(i, t, s) for i, (t, s) in enumerate(native) if s.startswith("ScreenSwap ")]
    if not events and not swaps:
        return None
    pauses = [(i, t, s) for i, (t, s) in enumerate(native) if s.startswith("PgoRest ")]
    if (len(events) != 2 or len(pauses) != 2 or height != 1080
            or not pauses[0][0] < events[0][0] < events[1][0] < pauses[1][0]
            or any(t != pid for _, t, _ in events) or any(t != tid for _, t, _ in pauses)
            or any(s.startswith("StartupPresent ") for _, s in native)):
        raise ValueError("Changed or mixed screen-rest session")
    armed = re.fullmatch(r"ScreenRest armed surface=(\d+)", events[0][2])
    ready = re.fullmatch(r"ScreenRest resumed surface=(\d+) battery=(\d+)", events[1][2])
    if (not armed or not ready or not int(armed[1])
            or not 0 < int(ready[2]) <= 389 or not pauses[0][2].startswith("PgoRest begin ")
            or not pauses[1][2].startswith("PgoRest end ")
            or not pauses[1][2].endswith(" battery="+ready[2])):
        raise ValueError("Surface or battery changed during screen rest")
    old, new = int(armed[1]), int(ready[1])
    if swaps or old != new:
        expected = [(pid, f"ScreenSwap lost surface={old}"),
                    (pid, f"ScreenSwap queued old={old} new={new}"),
                    (tid, "ScreenSwap ready width=1920 height=1080")]
        if (new != old+2 or [(t, s) for _, t, s in swaps] != expected
                or not events[0][0] < swaps[0][0] < swaps[1][0] < events[1][0]
                or swaps[2][0] <= pauses[1][0]):
            raise ValueError("Missing or invalid presentation surface replacement")
    return dict(surface=old, resumed_surface=new, resume_c=int(ready[2])/10)


def activation(log, pid, height):
    jobs = list(rows(log, pid, "OriJobs"))
    start = [(t, s) for t, s in jobs if s.startswith("PlayStart ")]
    if len(start) != 1 or any(s.startswith(("LogicCancel", "LogicWindow", "MainWindow")) for _,s in jobs):
        raise ValueError("Missing, repeated or cancelled activation")
    tid, msg = start[0]
    m = re.fullmatch(r"PlayStart frame=(\d+) unit=2540", msg)
    if not m or not int(m[1]) or int(m[1]) % 120:
        raise ValueError("Unexpected activation frame or unit")
    first = int(m[1])
    native = list(rows(log, pid, "OriNative"))
    startup_summary(native, tid, height)
    screen_summary(native, pid, tid, height)
    if [(t,s) for t,s in native if s.startswith("GuestSurface ")] != [
            (tid, "GuestSurface request="+SIZES[height])]:
        raise ValueError("Wrong resolution")
    # The first CopyTrial event reports capability. A separate event records
    # the actual transition to RCpc once the scene shows an image.
    trial = [(t,s) for t,s in native if s.startswith("CopyTrial ")]
    if (len(trial) != 2 or trial[0] != (tid, "CopyTrial supported=1 run=2")
            or trial[1][0] != tid):
        raise ValueError("Missing or repeated RCpc activation")
    switch = re.fullmatch(r"CopyTrial frame=(\d+) rcpc=1", trial[1][1])
    if not switch or not 0 < int(switch[1]) <= first:
        raise ValueError("Invalid RCpc switch")
    if (pool_size(log,pid) != 8 or any(rows(log,pid,"OriPerf")) or
            any(s.startswith(("PGO write=", "PGO snapshot=")) for _,s in native) or
            any(s.startswith(("PresentProbe ", "ActorMesh ")) or "inspect=1" in s
                for _,s in rows(log,pid,"OriTextures"))):
        raise ValueError("Unexpected pool, training or instrumentation")
    validate(log, pid, tid, first, "resources-wide")
    return tid, first


def boundaries(log, pid, tid, first):
    found = []
    ready = []
    for line in log.splitlines():
        m = re.search(r"(\d+\.\d+)\s+(\d+)\s+(\d+) I OriJobs\s*:\s*(.*)$", line)
        if not m or not m[4].startswith(("PlayActive ", "PgoWindow ", "LogicCancel ")):
            continue
        if int(m[2]) != pid or int(m[3]) != tid or m[4].startswith("LogicCancel "):
            raise ValueError("Changed process, worker or batch")
        if m[4].startswith("PlayActive "):
            ready.append(m[4])
            continue
        index = len(found)
        frame = first + (index+1)*120
        if (index >= len(ORDER) or m[4] != f"PgoWindow frame={frame} index={index} trained={ORDER[index]}"
                or not ready or ready[-1] != f"PlayActive frame={frame} unit=2540"):
            raise ValueError("Unexpected comparison window order or missing active batch")
        stamp = round(float(m[1])*1e9)
        if found and stamp <= found[-1]:
            raise ValueError("Unordered timestamp")
        found.append(stamp)
    return found


def comparison(samples):
    """Pool intervals, never average rounded window rates."""
    control,pgo = map(interval_stats,samples)
    return dict(control=control,pgo=pgo,
                delta_fps=round(pgo["fps"]-control["fps"],3),
                percent=round(100*(pgo["fps"]/control["fps"]-1),2))


def analyze(events, edges, buffers, height, pid, tid, first, keys=4):
    if len(edges) not in (5,9):
        raise ValueError("Need at least one complete balanced comparison")
    if len(buffers)<2 or {b[2] for row in buffers for b in row["buffers"]} != {SIZES[height]}:
        raise ValueError("Unverified display resolution")
    layers = {r["layer"] for r in buffers}
    stamps, previous = set(), set()
    live = {}
    thermals = []
    for row in events:
        if (row["pid"],row["tid"]) != (pid,tid) or layers != {row["layer"].split()[0]}:
            raise ValueError("Surface or process changed")
        prefix, data = row["data"].replace("\r","").split("\nTimes\n")
        times, task = data.split("\nTask\n")
        current = {int(x) for x in re.findall(r"(?m)^\d+\s+(\d+)\s+\d+$", times) if 0<int(x)<PENDING}
        if not current:
            continue
        if previous and previous.isdisjoint(current) and max(previous)<edges[-1] and min(current)>edges[0]:
            raise ValueError("Missed SurfaceFlinger samples")
        previous = current
        stamps.update(current)
        for frame,scene,n in re.findall(r"Live (\d+) \d+ \d+ (-?\d+) \d+ (\d+)",prefix):
            f = int(frame)
            if first <= f <= first+120*len(edges):
                live[f] = (int(scene),int(n))
        if any(first<=int(f)<=first+120*len(edges) for f in re.findall(r"Surface 0 nonblack=0 frame=(\d+)",prefix)):
            raise ValueError("Black frame during trial")
        thermals.extend(int(x)/10 for x in re.findall(r"temperature: (\d+)",task))
    if (not live or set(live.values()) != {(299,keys)} or min(live)>first+120
            or max(live)<first+120*(len(edges)-1) or not thermals):
        raise ValueError("Changed controls, scene or incomplete telemetry")
    if not stamps or min(stamps)>edges[0] or max(stamps)<edges[-1]:
        raise ValueError("Incomplete presentation coverage")
    samples = [[],[]]
    by_round = []
    block = [[],[]]
    windows = []
    for index,(left,right) in enumerate(zip(edges,edges[1:]),1):
        shown = sorted(t for t in stamps if left<=t<right)
        if abs(len(shown)-120)>4:
            raise ValueError(f"Window {index} has {len(shown)} presentations, expected about 120")
        # Delay between the CPU and scanout can put the preceding queue's
        # buffers at the start of the window. Trim both ends symmetrically.
        inside = shown[4:-4]
        deltas = [b-a for a,b in zip(inside,inside[1:])]
        samples[ORDER[index]].extend(deltas)
        block[ORDER[index]].extend(deltas)
        if index % 4 == 0:
            by_round.append(comparison(block))
            block = [[],[]]
        windows.append(dict(index=index,trained=bool(ORDER[index]),presentations=len(shown),
                            **interval_stats(deltas)))
    return dict(pid=pid,tid=tid,scene=299,keys=keys,size=SIZES[height],windows=windows,
                battery_c=[min(thermals),max(thermals)],by_round=by_round,**comparison(samples))


def replay(prefix, pid, height, launch, *, first_round=False, at_menu=False):
    """Recover a complete, balanced round without restarting or touching the device."""
    tid, first = activation(launch, pid, height)
    history = Path(prefix+"windows.log").read_text(encoding="utf8")
    edges = boundaries(history,pid,tid,first)
    if first_round:
        edges = edges[:5]
    elif len(edges) != 9:
        raise ValueError("Incomplete second round. Use --first-round only for a complete ABBA block")
    events = [json.loads(s) for s in Path(prefix+"pair.jsonl").read_text(encoding="utf8").splitlines()]
    buffers = json.loads(Path(prefix+"buffers.json").read_text(encoding="utf8"))
    keys = menu_keys(launch,pid,at_menu=at_menu)
    check_spawn_inputs(launch,pid,keys)
    report = analyze(events,edges,buffers,height,pid,tid,first,keys)
    report["rounds"] = len(report["by_round"])
    startup = startup_summary(list(rows(launch, pid, "OriNative")), tid, height)
    if startup:
        report["startup_present"] = startup
    screen = screen_summary(list(rows(launch, pid, "OriNative")), pid, tid, height)
    if screen:
        report["screen_rest"] = screen
    report["start_screen"] = "menu" if at_menu else "title"
    name = "pair-first-round.json" if first_round else "pair.json"
    Path(prefix+name).write_text(json.dumps(report,indent=2),encoding="utf8")
    print(report["control"],report["pgo"],report["percent"],flush=True)
    return report


def measure(prefix, pid, height, launch, *, check=None, at_menu=False):
    phone, info = device()
    if info["model"]!="2311DRK48I" or phone("shell", f"dumpsys package {PACKAGE} | grep versionName | head -1").strip() not in ("versionName=0.20.56-pgo-use","versionName=0.20.57-pgo-use"):
        raise ValueError("Unexpected device or APK")
    tid,first=activation(launch,pid,height)
    check_spawn_inputs(launch,pid,menu_keys(launch,pid,at_menu=at_menu))
    serial=phone("get-serialno")
    def verify():
        if check:
            check()
        guard(phone("shell",f"""pidof {PACKAGE}
dumpsys window policy |grep showing=|head -1
dumpsys battery |grep temperature:
dumpsys thermalservice |grep 'Thermal Status:'|head -1
dumpsys window |grep -E 'mCurrentFocus|mHoldScreenWindow'"""),pid)
    verify()
    data=Path(prefix+"pair.jsonl")
    sizes=Path(prefix+"buffers.json")
    history=Path(prefix+"windows.log")
    stop=Event()
    capture(serial,pid,2,sizes)
    buffers=json.loads(sizes.read_text())
    if {b[2] for r in buffers for b in r["buffers"]}!={SIZES[height]}:
        raise ValueError("Unexpected active buffers")
    with ThreadPoolExecutor(max_workers=1) as pool:
        active=pool.submit(collect,serial,pid,tid,data,235,2.0,stop=stop)
        try:
            end=time.monotonic()+220
            count=0
            while time.monotonic()<end:
                verify()
                log=phone("shell",f"logcat --pid={pid} -d -v monotonic -s OriJobs:I")
                history.write_text(log,encoding="utf8")
                edges=boundaries(log,pid,tid,first)
                if len(edges)!=count:
                    count=len(edges)
                    print("PGO windows",count,flush=True)
                if count==9:
                    time.sleep(2.7)
                    verify()
                    break
                if active.done():
                    active.result()
                    raise ValueError("Display capture interrupted")
                time.sleep(1)
        finally:
            stop.set()
        active.result()
    return replay(prefix,pid,height,launch,first_round=len(edges)<9,at_menu=at_menu)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix")
    parser.add_argument("pid",type=int)
    parser.add_argument("height",type=int,choices=SIZES)
    parser.add_argument("launch",type=Path)
    parser.add_argument("--replay",action="store_true",help="Analyze saved files without ADB")
    parser.add_argument("--first-round",action="store_true",help="Recover only a complete first ABBA round")
    parser.add_argument("--at-menu",action="store_true",help="Confirmed main menu after title pause, three commands remaining")
    args=parser.parse_args()
    if args.first_round and not args.replay:
        parser.error("--first-round requires --replay")
    launch = args.launch.read_text(encoding="utf8")
    if args.replay:
        replay(args.prefix,args.pid,args.height,launch,first_round=args.first_round,at_menu=args.at_menu)
    else:
        measure(args.prefix,args.pid,args.height,launch,at_menu=args.at_menu)
