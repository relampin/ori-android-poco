"""Check a single 0.20.55 task-0 crossover on the 720p save. No FPS here."""
import argparse
import json
from pathlib import Path
import re
from statistics import mean, median

from poco_resources import pool_size, validate
from poco_stages import frame_row, logic_profile, packets, resolve, verify_image
from poco_workers import rows


ORDER = (2471, 2471, 2540, 2541, 2541, 2540, 2471)


def window_edges(log, pid):
    jobs = list(rows(log, pid, "OriJobs"))
    starts = [(t, s) for t, s in jobs if s.startswith("PlayStart ")]
    if len(starts) != 1:
        raise ValueError("Missing or repeated play start")
    tid, msg = starts[0]
    m = re.fullmatch(r"PlayStart frame=(\d+) unit=2550", msg)
    if not m or not int(m[1]) or int(m[1]) % 120:
        raise ValueError("Expected crossover mode")
    start = int(m[1])
    expected = []
    for i, unit in enumerate(ORDER):
        end = start + (i+1)*120
        expected.append((tid, f"BatchEnd frame={end} index={i} unit={unit}"))
        if i+1 < len(ORDER):
            expected.append((tid, f"PlayActive frame={end} unit=2550"))
    expected.append((tid, f"BatchComplete frame={end}"))
    if [(t, s) for t, s in jobs if s.startswith(("Batch", "PlayActive", "Logic"))] != expected:
        raise ValueError("Missing, cancelled or reordered crossover")
    return tid, start, end


def analyze(log, pid, image, *, pool_mib=None):
    tid, start, end = window_edges(log, pid)
    if pool_mib is not None and pool_size(log,pid) != pool_mib:
        raise ValueError("Wrong DXVK memory pool")
    # ResourcesOff is expected one frame after the measured range. Verify
    # that teardown came after the last interval, not during a window.
    native = list(rows(log, pid, "OriNative"))
    off = [(t, s) for t, s in native if s.startswith("ResourcesOff ")]
    if off and off != [(tid, f"ResourcesOff frame={end+1} level=299")]:
        raise ValueError("Early teardown")
    activation = validate(log.split("ResourcesOff ", 1)[0], pid, tid, start, "resources-base-timing")
    if (not activation["staged_updates"] or
            [(t, s) for t, s in native if s.startswith("GuestSurface ")] != [(tid, "GuestSurface request=1280x720")]):
        raise ValueError("Different resolution or DXVK path")
    frames, live, color = {}, [], []
    for t, msg in native:
        if msg.startswith("Stage53 "):
            row = frame_row(msg)
            f = row["frame"]
            if t != tid or f != start+len(frames)+1 or f > end:
                raise ValueError("Wrong owner or discontinuity")
            frames[f] = row
        m = re.fullmatch(r"Live (\d+) \d+ \d+ (-?\d+) (\d+) (\d+) (-?\d+)", msg)
        if m and start <= int(m[1]) <= end:
            live.append(tuple(map(int, m.groups())))
        m = re.fullmatch(r"Surface 0 nonblack=(\d+) frame=(\d+)", msg)
        if m and start <= int(m[2]) <= end:
            if int(m[1]) == 0:
                raise ValueError("Black sample")
            color.append(int(m[2]))
    if len(frames) != len(ORDER)*120:
        raise ValueError("Incomplete crossover")
    if (len(live) < 3 or any(r[1] != 299 or r[4] <= 0 for r in live)
            or len({r[2:4] for r in live}) != 1
            or any(b[0] <= a[0] for a, b in zip(live, live[1:]))):
        raise ValueError("Scene, texture or input changed")
    bounds = [start]+color+[end+1]
    if any(b-a > 125 or b < a for a, b in zip(bounds, bounds[1:])):
        raise ValueError("Missing display checks")
    pcs, lost = packets(native, tid, every=True)
    if any(f not in pcs and f not in lost for f in range(start+121, end+1)):
        raise ValueError("Missing CPU packets")
    names = resolve(image, (pc for f in pcs for _, pc in pcs[f]))
    windows = []
    arms = {}
    for i, unit in enumerate(ORDER):
        if not i:
            continue
        first = start+i*120+1
        data = [frames[f] for f in range(first, first+120)]
        arms.setdefault(unit, []).extend(data)
        windows.append(dict(first=first, last=first+119, unit=unit,
                            main_mean_us=mean(r["main"] for r in data),
                            main_median_us=median(r["main"] for r in data),
                            render_mean_us=mean(r["render"] for r in data)))
    summary = {}
    for unit, data in arms.items():
        summary[unit] = dict(main_mean_us=mean(r["main"] for r in data),
                             main_median_us=median(r["main"] for r in data),
                             render_mean_us=mean(r["render"] for r in data),
                             wall_mean_us=mean(r["wall"] for r in data),
                             frame_groups=logic_profile(data, pcs, lost, names))
    return dict(pid=pid, tid=tid, start=start, end=end, colors=color, live=live, pool_mib=pool_mib,
                timer_drops=lost, windows=windows, by_unit=summary)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("log", type=Path)
    p.add_argument("pid", type=int)
    p.add_argument("--compact-pool", action="store_true")
    p.add_argument("--version",choices=("0.20.55","0.20.56","0.20.57"),default="0.20.55")
    args = p.parse_args()
    if args.version in ("0.20.56","0.20.57"):args.compact_pool=True
    image, sha = verify_image(True, args.version, compact=args.compact_pool)
    report = analyze(args.log.read_text(encoding="utf8"), args.pid, image,
                     pool_mib=8 if args.compact_pool else 16)
    report["apk_sha256"] = sha
    args.log.with_suffix(".batch.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    for unit, row in report["by_unit"].items():
        print(unit, "main CPU us", row["main_mean_us"], "render CPU us", row["render_mean_us"])
