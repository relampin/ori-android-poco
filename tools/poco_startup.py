"""Compare cold launches up to the title, separately from gameplay FPS."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re

from poco_pgo_bench import startup_summary
from poco_workers import rows


def timeline(log, pid, *, required=False):
    native = list(rows(log, pid, "OriNative"))
    display = [(t, s) for t, s in native if s.startswith("GuestSurface ")]
    if len(display) != 1 or display[0][1] != "GuestSurface request=1920x1080":
        raise ValueError("Expected one Full HD surface request")
    tid = display[0][0]
    stamps = {}
    live = []
    for line in log.splitlines():
        row = next(rows(line, pid, "OriNative"), None)
        if row is None:
            continue
        worker, msg = row
        for key, prefix in (("window", "PGO window brightness=0.015"),
                            ("title", "PgoRest begin frame=")):
            if not msg.startswith(prefix):
                continue
            if key in stamps or (key == "title" and worker != tid):
                raise ValueError("Repeated or misplaced startup marker")
            stamps[key] = line[:18]
            if key == "title":
                frame = int(msg.split("=")[-1])
        if msg.startswith("Live ") and "window" in stamps and "title" not in stamps:
            live.append(tuple(map(int, msg.split()[1:])))
    if set(stamps) != {"window", "title"} or not live or any(len(x) != 7 for x in live):
        raise ValueError("Incomplete startup telemetry")
    if live[-1][3] != 8 or not 0 <= live[-1][0] < frame:
        raise ValueError("Incomplete startup or title not reached")
    if any(x[5] for x in live) or not any(x[3] == 307 for x in live):
        raise ValueError("Missing loading scene or input during startup")
    return dict(stamps=stamps, title_frame=frame, shaders=live[-1][1],
                max_sampled_pss_kib=max(x[2] for x in live),
                startup_present=startup_summary(native, tid, 1080, required=required))


def thermal_report(info, samples, *, clock_offset=0):
    """Offset = host minus device seconds. Use a band for clock/sensor skew."""
    if not samples or any(t1 >= t2 for (t1, *_), (t2, *_) in zip(samples, samples[1:])):
        raise ValueError("Unordered or empty thermal series")
    year = datetime.fromtimestamp(samples[0][0]).year
    def epoch(key):
        local = str(year)+"-"+info["stamps"][key]
        return datetime.strptime(local, "%Y-%m-%d %H:%M:%S.%f").timestamp()+clock_offset
    start, end = epoch("window"), epoch("title")
    if not (start < end and start-2 <= samples[0][0] <= start+20):
        raise ValueError("Clock mismatch or no early battery sample")
    during = [x for x in samples if x[0] <= end+10]
    if any(len(temps) < 2 or not all(0 < v < 100 for v in temps)
           or status is None for _, temps, status in during):
        raise ValueError("Missing thermal evidence")
    near = [max(temps) for t, temps, _ in during if abs(t-end) <= 10]
    if not near:
        raise ValueError("No readings around the title pause")
    return dict(window_to_title_s=round(end-start, 3),
                first_sample_s=round(samples[0][0]-start, 1),
                initial_max_c=max(samples[0][1]), title_max_range_c=[min(near), max(near)],
                highest_status=max(x[2] for x in during), **info)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("thermal", type=Path)
    parser.add_argument("pid", type=int)
    parser.add_argument("--clock-offset", type=float, default=0)
    parser.add_argument("--require-startup-present", action="store_true")
    args = parser.parse_args()
    info = timeline(args.log.read_text(encoding="utf8"), args.pid,
                    required=args.require_startup_present)
    records = list(map(json.loads, args.thermal.read_text(encoding="utf8").splitlines()))
    print(json.dumps(thermal_report(info, records, clock_offset=args.clock_offset), indent=2))
