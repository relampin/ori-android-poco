"""Validate a 0.20.52 resource mode before a bounded 720p traversal."""
import argparse
from pathlib import Path
import re
import time
from phone_test import device
from poco_reuse import RESOURCE_MODES
from poco_route import PACKAGE, run_route, steady_start, resumed_steady_start
from poco_workers import rows


def validate(log, pid, tid, first, trial):
    variant, timing = RESOURCE_MODES[trial]
    mode = ("base", "read", "bc7", "both").index(variant)
    observed = []
    for thread, msg in rows(log, pid, "OriNative"):
        if msg.startswith(("ResourcesOff ", "StreamHints ")):
            raise ValueError("Resources cancelled or incompatible reader")
        if not timing and msg.startswith(("FrameIO ", "SceneCache ")):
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
    return dict(version="0.20.52", mode=variant, timing=timing, lanes=lanes, reader=reader, frame=frame)


def measure(prefix, pid, trial, route, launch=None):
    if pid <= 0 or route not in ("cycle", "hill"):
        raise ValueError("Invalid route or PID")
    phone, info = device()
    if (info["model"] != "2311DRK48I" or phone("shell", f"pidof {PACKAGE} || true") != str(pid)
            or phone("shell", f"dumpsys package {PACKAGE} | grep versionName | head -1").strip() != "versionName=0.20.52"):
        raise ValueError("Expected the current POCO 0.20.52 process")

    def history():
        return phone("shell", f"logcat -d --pid={pid} -v threadtime -s OriNative:I OriJobs:I OriPerf:I OriTextures:I")

    log = history()
    start = Path(launch).read_text(encoding="utf8") if launch else log
    tid, first = steady_start(start, pid)
    details = validate(start, pid, tid, first, trial)
    if launch:
        tid, first = resumed_steady_start(start, log, pid)
        if "ResourcesOff " in log or "ResourcesOn " in log:
            raise ValueError("Unexpected change in resource mode")
    details["route"] = route
    print(details, flush=True)
    try:
        run_route(prefix, phone, info, pid, tid, 2471, first, None, log,
                  resumed=bool(launch), resources=details)
    finally:
        dest = Path(prefix + "end-" + str(time.time_ns()) + ".log")
        dest.write_text(history(), encoding="utf8")
        print(dest)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("prefix")
    p.add_argument("pid", type=int)
    p.add_argument("trial", choices=RESOURCE_MODES)
    p.add_argument("--route", choices=("cycle", "hill"), default="cycle")
    p.add_argument("--launch-log", type=Path)
    args = p.parse_args()
    measure(args.prefix, args.pid, args.trial, args.route, args.launch_log)
