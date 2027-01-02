"""Validate a resource and logic mode before a bounded 720p traversal."""
import argparse
import json
from pathlib import Path
import re
import time
from phone_test import device
from poco_reuse import RESOURCE_MODES, LOGIC_BATCHES
from poco_route import PACKAGE, run_route, steady_start, resumed_steady_start
from poco_workers import rows


def pool_size(log, pid):
    pool = [s for _, s in rows(log, pid, "OriTextures") if s.startswith("Pool ")]
    for size in (8,16):
        if pool == [f"Pool chunkMiB={size}"]:
            return size
    raise ValueError("Missing or ambiguous DXVK memory pool")


def validate(log, pid, tid, first, trial):
    if trial in LOGIC_BATCHES:
        variant, timing = "base", LOGIC_BATCHES[trial][2]
    else:
        variant, timing = RESOURCE_MODES[trial]
    mode = ("base", "read", "bc7", "both").index(variant)
    observed, staged = [], []
    if not timing and any(s.startswith("VkAlloc ") for _, s in rows(log, pid, "OriTextures")):
        raise ValueError("Unexpected allocation probe")
    for thread, msg in rows(log, pid, "OriNative"):
        if msg.startswith("StagedUpdates "):
            staged.append(msg)
        if msg.startswith(("ResourcesOff ", "StreamHints ")):
            raise ValueError("Resources cancelled or incompatible reader")
        if not timing and msg.startswith(("FrameIO ", "SceneCache ", "Stage53 ", "StageTimer ",
                                          "StagePC ", "StageDrop ", "StageEmpty ")):
            raise ValueError("Unexpected instrumentation")
        if msg.startswith("ResourcesOn "):
            match = re.fullmatch(r"ResourcesOn frame=(\d+) mode=(\d+) reader=(\d+) lanes=(\d+) timing=(\d+)", msg)
            if not match or thread != tid:
                raise ValueError("Invalid resource activation")
            observed.append(tuple(map(int, match.groups())))
    if len(observed) != 1:
        raise ValueError("Expected one resource activation")
    frame, flags, reader, lanes, meter = observed[0]
    if ((frame, flags, reader, meter) != (first, mode, mode & 1, int(timing)) or
            (not 2 <= lanes <= 8 if mode & 2 else lanes != 0)):
        raise ValueError("Unexpected resource mode or fallback")
    if trial in LOGIC_BATCHES and not staged:
        raise ValueError("Missing staged DXVK path")
    if staged and (variant != "base" or staged != ["StagedUpdates enabled=1 limit=4096"]):
        raise ValueError("Invalid staged update trial")
    return dict(mode=variant, timing=timing, lanes=lanes, reader=reader, frame=frame,
                staged_updates=bool(staged))


def diagnostic(log, pid, tid, details):
    """Cumulative cache counters and selected slow frames, never average FPS."""
    if not details["timing"]:
        raise ValueError("Missing diagnostic mode")
    cache = None
    samples = []
    textures = []
    for thread, msg in rows(log, pid, "OriNative"):
        if msg.startswith("ResourcesOff "):
            raise ValueError("Cancelled during measurement")
        if not msg.startswith(("SceneCache ", "FrameIO ")):
            continue
        data = {k: int(v) for k, v in re.findall(r"(\w+)=(-?\d+)", msg)}
        if thread != tid or data["frame"] < details["frame"] or min(data.values()) < 0:
            raise ValueError("Invalid resource sample")
        if msg.startswith("SceneCache "):
            if not details["reader"] or (cache and (data["frame"] <= cache["frame"] or
                    any(data[key] < value for key, value in cache.items()))):
                raise ValueError("Unexpected cache counters")
            cache = data
        else:
            if data["invalid"] or data["level"] != 299 or (samples and data["frame"] <= samples[-1]["frame"]):
                raise ValueError("Invalid frame timing")
            samples.append(data)
    for thread, msg in rows(log, pid, "OriJobs"):
        if not msg.startswith("Texture blocks="):
            continue
        m = re.fullmatch(r"Texture blocks=(\d+) lanes=(\d+) active=(\d+) cpus=([0-9a-f]+) us=(\d+)", msg)
        if (not m or thread != tid or not 1 <= int(m[3]) <= int(m[2]) <= max(1, details["lanes"])
                or int(m[1]) < 262144 or not int(m[5])):
            raise ValueError("Invalid texture timing")
        textures.append(dict(blocks=int(m[1]), lanes=int(m[2]), active=int(m[3]),
                             cpu_mask=int(m[4], 16), us=int(m[5])))
    return dict(resources=details, cache=cache, large_decodes=textures, selected_frames=samples)


def join_logs(chunks):
    """Only concatenate exactly overlapping logcat snapshots of the same run."""
    merged = []
    for chunk in chunks:
        lines = [s for s in chunk.splitlines() if s and not s.startswith("--------- ")]
        if not lines:
            raise ValueError("Empty capture")
        if not merged:
            merged = lines
            continue
        for count in range(min(len(lines), len(merged)), 3, -1):
            if merged[-count:] == lines[:count]:
                merged.extend(lines[count:])
                break
        else:
            raise ValueError("Missing exact overlap between logcat snapshots")
    return "\n".join(merged) + "\n"


def check_spawn_inputs(log, pid, expected):
    """Reject movement before PlayStart even if the character later stops."""
    if type(expected) is not int or expected < 0:
        raise ValueError("Invalid initial input count")
    seen = False
    for _, msg in rows(log, pid, "OriNative"):
        m = re.fullmatch(r"Live \d+ \d+ \d+ 299 \d+ (\d+) -?\d+", msg)
        if m:
            seen = True
            if int(m[1]) != expected:
                raise ValueError("Unexpected input before the route")
    if not seen:
        raise ValueError("Missing scene 299 input history")


def clean_release(release, trial):
    """Only the final PGO binary can join the two clean wide comparisons."""
    if release in ("versionName=0.20.56-pgo-use","versionName=0.20.57-pgo-use"):
        return trial in ("resources-wide", "resources-wide330")
    if release in ("versionName=0.20.52", "versionName=0.20.53"):
        return trial in RESOURCE_MODES
    return (release in ("versionName=0.20.54", "versionName=0.20.55", "versionName=0.20.56", "versionName=0.20.57")
            and (trial in RESOURCE_MODES or trial in LOGIC_BATCHES))


def measure(prefix, pid, trial, route, launch=None, snapshots=(), *, expected_keys=None):
    if pid <= 0 or route not in ("cycle", "hill", "climb"):
        raise ValueError("Invalid route or PID")
    phone, info = device()
    release = phone("shell", f"dumpsys package {PACKAGE} | grep versionName | head -1").strip()
    if (info["model"] != "2311DRK48I" or phone("shell", f"pidof {PACKAGE} || true") != str(pid)
            or not clean_release(release, trial)):
        raise ValueError("Unexpected POCO process or release")

    def history():
        return phone("shell", f"logcat -d --pid={pid} -v threadtime -s OriNative:I OriJobs:I OriPerf:I OriTextures:I")

    log = history()
    if snapshots:
        if launch:
            raise ValueError("Use either a continuous history or a resumed session")
        log = join_logs([Path(file).read_text(encoding="utf8") for file in snapshots] + [log])
    start = Path(launch).read_text(encoding="utf8") if launch else log
    unit = LOGIC_BATCHES[trial][1] if trial in LOGIC_BATCHES else 2471
    if expected_keys is not None:
        check_spawn_inputs(start, pid, expected_keys)
    tid, first = steady_start(start, pid, unit)
    details = validate(start, pid, tid, first, trial)
    if release in ("versionName=0.20.54","versionName=0.20.55","versionName=0.20.56","versionName=0.20.57","versionName=0.20.56-pgo-use","versionName=0.20.57-pgo-use") and details["mode"]=="base" and not details["staged_updates"]:
        raise ValueError("Missing staged DXVK control")
    if launch:
        tid, first = resumed_steady_start(start, log, pid, unit)
        if "ResourcesOff " in log or "ResourcesOn " in log:
            raise ValueError("Unexpected change in resource mode")
    details["version"] = release.removeprefix("versionName=")
    if details["version"] in ("0.20.55","0.20.56","0.20.57","0.20.56-pgo-use","0.20.57-pgo-use") and details["staged_updates"]:
        details["pool_mib"] = pool_size(start,pid)
        if details["version"] in ("0.20.56-pgo-use","0.20.57-pgo-use") and details["pool_mib"] != 8:
            raise ValueError("Unexpected DXVK pool for PGO comparison")
    details["route"] = route
    if expected_keys is not None:
        details["expected_keys"] = expected_keys
    print(details, flush=True)
    # A burst of diagnostic packets can rotate logcat before the end of the
    # route. Keep only exactly overlapping snapshots. Leave clean runs alone.
    previous = log

    def continuous():
        nonlocal previous
        previous = join_logs([previous, history()])
        return previous

    capture = continuous if snapshots or (details["timing"] and details["version"] != "0.20.52") else None
    try:
        run_route(prefix, phone, info, pid, tid, unit, first, None, log,
                  resumed=bool(launch), resources=details, capture_history=capture)
    finally:
        dest = Path(prefix + "end-" + str(time.time_ns()) + ".log")
        if capture:
            dest.write_text(previous, encoding="utf8")
        dest.write_text((capture or history)(), encoding="utf8")
        print(dest)
    if details["timing"]:
        summary = diagnostic(dest.read_text(encoding="utf8"), pid, tid, details)
        dest.with_suffix(".diagnostic.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
        print(summary["large_decodes"], summary["cache"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("prefix")
    p.add_argument("pid", type=int)
    p.add_argument("trial", choices=(*RESOURCE_MODES,*LOGIC_BATCHES))
    p.add_argument("--route", choices=("cycle", "hill", "climb"), default="cycle")
    p.add_argument("--launch-log", type=Path)
    p.add_argument("--history", type=Path, nargs="+", default=[])
    p.add_argument("--expected-keys", type=int, help="Número de entradas do menu na execução de referência.")
    args = p.parse_args()
    measure(args.prefix, args.pid, args.trial, args.route, args.launch_log, args.history,
            expected_keys=args.expected_keys)
