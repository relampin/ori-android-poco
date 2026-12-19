"""Attribute selected 0.20.53 frames to guest workers and host API calls."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile

from build import OUT
from poco_resources import diagnostic, validate
from poco_stall import resolve
from poco_workers import rows

OPS = ("create", "map", "unmap", "copy", "update", "mips", "query", "flush",
       "buffer", "misc", "sleep")
REASONS = ("object", "mutex", "critical", "condition", "timer", "other")


def frame_row(msg):
    fields = dict(word.split("=") for word in msg.split()[1:])

    def numbers(key, n):
        values = [int(v) for v in fields[key].split("/")]
        if len(values) != n or min(values) < 0:
            raise ValueError("Bad stage field " + key)
        return values

    r = {key: numbers(key, 1)[0] for key in ("frame", "wall", "main", "render", "other",
                                              "unmatched", "failed", "errors")}
    if not r["frame"] or not r["wall"] or r["errors"]:
        raise ValueError("Invalid timing or worker handoff")
    r["ops"] = {}
    for name in (*OPS, "mapped"):
        count, us = numbers(name, 2)
        if (not count and us) or (name != "mapped" and us > r["wall"]):
            raise ValueError("Inconsistent stage time")
        r["ops"][name] = {"count": count, "us": us}
    r["yields"] = dict(zip(REASONS, numbers("yields", len(REASONS))))
    op, owner, us = numbers("peak", 3)
    if op >= len(OPS)-1 or us > r["ops"][OPS[op]]["us"]:
        raise ValueError("Invalid longest call")
    r["peak"] = dict(operation=OPS[op], slot=owner, us=us)
    # The mapped interval is inclusive. It may overlap other maps and CPU
    # work. It is deliberately excluded from this sum of native calls.
    r["native_us"] = sum(r["ops"][key]["us"] for key in OPS if key != "sleep")
    r["cpu_us"] = sum(r[key] for key in ("main", "render", "other"))
    if r["native_us"] + r["ops"]["sleep"]["us"] > r["wall"]:
        raise ValueError("Stage durations exceed frame")
    return r


def packets(lines, tid):
    groups, dropped, timers = {}, {}, []
    for thread, msg in lines:
        if not msg.startswith(("StagePC ", "StageDrop ", "StageTimer ")):
            continue
        if thread != tid:
            raise ValueError("Another sampler thread")
        if msg.startswith("StageTimer "):
            timers.append(msg)
            continue
        if msg.startswith("StageDrop "):
            m = re.fullmatch(r"StageDrop frame=(\d+) samples=(\d+)", msg)
            if not m:
                raise ValueError("Bad loss record")
            dropped[int(m[1])] = int(m[2])
            continue
        m = re.fullmatch(r"StagePC frame=(\d+) index=(\d+) total=(\d+) data=((?:[0-9a-f]+/[0-9a-f]+,)+)", msg)
        if not m:
            raise ValueError("Bad PC packet")
        frame, index, total = map(int, m.groups()[:3])
        values = [tuple(int(v, 16) for v in pair.split("/")) for pair in m[4][:-1].split(",")]
        expected, group = groups.setdefault(frame, (total, []))
        if (not 8 <= total <= 4096 or total != expected or index != len(group)
                or len(values) != min(48, total-index) or any(s > 40 or pc > 0xffffffff for s, pc in values)):
            raise ValueError("Missing, reordered or invalid PC packet")
        group.extend(values)
    if timers != [f"StageTimer tid={tid} enabled=1 error=0"]:
        raise ValueError("Missing or disabled stage sampler")
    if any(len(g) != n for n, g in groups.values()):
        raise ValueError("Truncated sample group")
    return {k: g for k, (_, g) in groups.items() if k not in dropped}, dropped


def digest(f):
    h = hashlib.sha256()
    for chunk in iter(lambda: f.read(1024 * 1024), b""):
        h.update(chunk)
    return h.hexdigest()


def pause_totals(frames):
    """Sum only complete intervals over 200 ms. The clocks overlap."""
    slow = [r for r in frames if r["wall"] > 200000]
    ops = {op: {metric: sum(r["ops"][op][metric] for r in slow)
                for metric in ("count", "us")} for op in (*OPS, "mapped")}
    return dict(count=len(slow), ops=ops,
                totals={k: sum(r[k] for r in slow) for k in
                        ("wall", "cpu_us", "main", "render", "other", "native_us",
                         "samples", "unmatched", "failed")},
                io={k: sum(r["io"][k] for r in slow) for k in
                    ("reads", "bytes", "readUs", "presentUs")},
                yields={k: sum(r["yields"][k] for r in slow) for k in REASONS})


def verify_image(staged=False):
    directory = OUT/"dx-android/stage-updates" if staged else OUT
    record = directory/"install.json" if staged else OUT/"managed/apk-0.20.53-install.json"
    receipt = json.loads(record.read_text(encoding="utf8"))
    apk = directory/"Ori-Diagnostico-0.20.53.apk"
    image = OUT/"managed/apk/libunityboot.so"
    with apk.open("rb") as f:
        if not receipt["installed_verified"] or digest(f) != receipt["apk_sha256"]:
            raise ValueError("APK does not match the installation receipt")
    with ZipFile(apk) as z, z.open("lib/arm64-v8a/libboot.so") as f, image.open("rb") as lib:
        if digest(f) != digest(lib):
            raise ValueError("Local symbols do not match packaged ARM64 code")
    return image, receipt["apk_sha256"]


def analyze(log, run, image):
    pid, first, last = run["pid"], run["first"], run["last"]
    details = run["resources"]
    if (details["version"] != "0.20.53" or not details["timing"] or run["scene"] != 299
            or run["input_delta"] != 16 or first >= last):
        raise ValueError("Expected a complete diagnostic route")
    tid, start = steady_start_from_history(log, pid, first, last)
    trial = "resources-" + details["mode"] + "-timing"
    actual = validate(log, pid, tid, start, trial)
    if actual["staged_updates"] != details.get("staged_updates", False):
        raise ValueError("Different transfer path")
    if tid != run["tid"] or any(actual[k] != details[k] for k in ("frame", "mode", "reader", "lanes", "timing")):
        raise ValueError("Route differs from the launch")
    lines = list(rows(log, pid, "OriNative"))
    pcs, lost = packets(lines, tid)
    samples = diagnostic(log, pid, tid, details)["selected_frames"]
    io = {d["frame"]: d for d in samples if first < d["frame"] <= last}
    frames = {}
    for thread, msg in lines:
        if not msg.startswith("Stage53 "):
            continue
        if thread != tid:
            raise ValueError("Wrong frame owner")
        r = frame_row(msg)
        f = r["frame"]
        if not first < f <= last:
            continue
        if frames and f <= next(reversed(frames)):
            raise ValueError("Nonmonotonic stage report")
        if f in io and io[f]["wallUs"] != r["wall"]:
            raise ValueError("Different clock interval")
        if r["wall"] >= 100000 and f not in io:
            raise ValueError("Slow frame without FrameIO")
        r["io"] = io.get(f)
        frames[f] = r
    if not frames or any(f not in frames for f, x in io.items() if x["wallUs"] >= 100000):
        raise ValueError("Missing frame data")
    names = resolve(image, (pc for f in frames for _, pc in pcs.get(f, ())))
    total = Counter()
    for f, r in frames.items():
        hits, offsets, owners = Counter(), Counter(), Counter()
        for slot, pc in pcs.get(f, ()):
            name = names[pc].split("+")[0] if pc else "outside"
            hits[f"{slot}/{name}"] += 1
            owners[str(slot)] += 1
            if pc:
                offsets[f"{slot}/{names[pc]}"] += 1
        if r["wall"] > 200000:
            total.update(hits)
        r["samples"] = sum(hits.values())
        r["by_slot"] = dict(owners)
        r["hot_pc"] = offsets.most_common(8)
        r["hot"] = hits.most_common(8)
    return dict(resources=details, pid=pid, first=first, last=last, unit="us",
                dropped={k: v for k, v in lost.items() if first < k <= last},
                slow_samples=total.most_common(32), pauses=pause_totals(frames.values()),
                selected=list(frames.values()))


def steady_start_from_history(log, pid, first, last):
    # Only the start must be idle. The rest of the log includes the route.
    jobs = list(rows(log, pid, "OriJobs"))
    starts = [(t, int(m[1])) for t, line in jobs if (m := re.fullmatch(r"PlayStart frame=(\d+) unit=2471", line))]
    if len(starts) != 1 or starts[0][1] >= first:
        raise ValueError("Unconfirmed launch")
    tid, start = starts[0]
    active = []
    for t, line in jobs:
        if line.startswith("LogicCancel "):
            raise ValueError("Cancelled session")
        if line.startswith("PlayActive "):
            m = re.fullmatch(r"PlayActive frame=(\d+) unit=2471", line)
            if not m or tid != t or int(m[1]) != start + 120 * (len(active)+1):
                raise ValueError("Incomplete session")
            active.append(int(m[1]))
    if not active or active[-1] < last:
        raise ValueError("Missing final confirmation")
    surface = [(t, m) for t, m in rows(log, pid, "OriNative") if m.startswith("GuestSurface ")]
    if surface != [(tid, "GuestSurface request=1280x720")]:
        raise ValueError("Unexpected display")
    return tid, start


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("log", type=Path)
    p.add_argument("route", type=Path)
    args = p.parse_args()
    run = json.loads(args.route.read_text(encoding="utf8"))
    image, sha = verify_image(run["resources"].get("staged_updates", False))
    result = analyze(args.log.read_text(encoding="utf8"), run, image)
    result["apk_sha256"] = sha
    path = args.route.with_suffix(".stages.json")
    path.write_text(json.dumps(result, indent=2), encoding="utf8")
    print(path, len(result["selected"]), result["slow_samples"][:10])
