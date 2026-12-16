"""Attribute CPU samples to workers after the normal 720p RCpc transition."""
import argparse
import json
from pathlib import Path
import re

from poco_cpu import analyze
from poco_workers import rows

# The 0.20.43 wrapper exports its own name, but not the two inner functions.
# Each .text.<name> in logic426.o has no relocations and matched once in the
# verified executable segment. These are virtual addresses relative to the
# library base, never file offsets. Other builds retain their local labels.
LOCAL_SYMBOLS = {
    "078d674ed0387616c96e795cb1368e60fb3b8796ac4719f5636f7b65af527ca2": (
        (0x472ed88, 0x472f058, "ori_logic_gather"),
        (0x472f058, 0x472f284, "ori_logic_original"),
    ),
}


def select(native, perf, pid, frames):
    """Use complete 120-frame windows, skipping the window that activates RCpc."""
    if frames < 120 or frames % 120:
        raise ValueError("Use a positive multiple of 120 frames")
    timers = [(tid, msg) for tid, msg in rows(perf, pid, "OriPerf")
              if msg.startswith(("CpuTimer ", "WorkerTimer "))]
    if len(timers) != 1 or timers[0][1] != f"CpuTimer tid={timers[0][0]} enabled=1 error=0":
        raise ValueError("Expected only the CPU sampler")
    host = timers[0][0]
    events = list(rows(native, pid, "OriNative"))
    for key, expected in (("GuestSurface ", "GuestSurface request=1280x720"),
                          ("CopyTrial supported=", "CopyTrial supported=1 run=2")):
        if [(t,s) for t,s in events if s.startswith(key)] != [(host,expected)]:
            raise ValueError("Expected a single normal 720p launch with RCpc")
    transitions = [(t,s) for t,s in events if s.startswith(("CopyTrial frame=", "CopyTrial exit "))]
    if not transitions or transitions[0][0] != host:
        raise ValueError("Missing RCpc transition on sampled thread")
    match = re.fullmatch(r"CopyTrial frame=(\d+) rcpc=1", transitions[0][1])
    if not match:
        raise ValueError("RCpc was not activated")
    activated = int(match[1])
    # Leave room for a complete Live poll even if RCpc enabled just before
    # a 120-frame boundary. Keep the first eligible window, never the fastest.
    start = ((activated + 60 + 119) // 120)*120
    initial = start
    end = start + frames
    packets = []
    rejected = []
    for tid, msg in rows(perf, pid, "OriPerf"):
        if not msg.startswith("CpuEnd "):
            continue
        record = re.fullmatch(r"CpuEnd from=(\d+) to=(\d+) captured=(\d+) lost=(\d+)", msg)
        if not record or tid != host:
            raise ValueError("Malformed packet or incorrect CPU timer thread")
        a, b, count, lost = map(int, record.groups())
        if b <= start or a > end:
            continue
        if not count:
            raise ValueError("Empty CPU sample packet")
        if lost:
            # Restart on the next complete 120-frame boundary. Never join
            # disjoint packets or use timing or symbol counts for selection.
            rejected.append(dict(first=a, last=b, lost=lost))
            start = ((b+119)//120)*120
            end = start + frames
            packets.clear()
            continue
        packets.append((a, b))
    if packets != [(f+1, f+30) for f in range(start, end, 30)]:
        raise ValueError("Expected all 30-frame CPU windows in sequence")
    for _, text in transitions[1:]:
        change = re.search(r"frame=(\d+)", text)
        if not change or int(change[1]) <= end:
            raise ValueError("RCpc changed during the requested profile")

    live, surface = [], []
    for _, text in events:
        m = re.fullmatch(r"Live (\d+) \d+ \d+ (-?\d+) (\d+) (\d+) -?\d+", text)
        if m:
            live.append(tuple(map(int, m.groups())))
        m = re.fullmatch(r"Surface 0 nonblack=(\d+) frame=(\d+)", text)
        if m and start < int(m[2]) <= end:
            surface.append((int(m[2]), int(m[1])))
    before = [r for r in live if activated <= r[0] <= start]
    after = [r for r in live if r[0] >= end]
    if not before or not after:
        raise ValueError("Wait for Live samples surrounding the entire profile")
    points = [before[-1]] + [r for r in live if start < r[0] < end] + [after[0]]
    _, scene, blocks, inputs = points[0]
    if scene != 299 or not blocks or len({r[1:] for r in points}) != 1:
        raise ValueError("Scene, texture count or input changed")
    # A missing poll near 11 FPS leaves a gap of about 90 frames.
    if any(not 0 < b[0]-a[0] <= 75 for a,b in zip(points, points[1:])):
        raise ValueError("Discontinuous Live samples")
    bounds = [start] + [f for f,_ in surface] + [end+1]
    if any(not color for _,color in surface) or any(
            not 0 < b-a <= 120 for a,b in zip(bounds,bounds[1:])):
        raise ValueError("Missing or black surface sample")
    return start+1, end, dict(host_tid=host, rcpc_frame=activated, scene=scene,
                              initial_first=initial+1, rejected_packets=rejected,
                              bc7=blocks, inputs=inputs, live_samples=len(points),
                              surface_samples=len(surface))


def verify(report, first, last, host, digest):
    if report["lost"] or (report["from_frame"],report["to_frame"]) != (first,last):
        raise ValueError("Incomplete CPU sample range")
    if report["image_sha256"] != digest:
        raise ValueError("Image does not match the verified APK library")
    keys = report["workers"]
    if ([k for k in keys if k.startswith("0/")] != [f"0/{host}"] or
            sum(k.startswith("11/") for k in keys) != 1):
        raise ValueError("Missing or recycled main or presentation worker")


def profile(prefix, pid, frames, image, digest):
    def read(tag):
        return Path(str(prefix)+tag+".log").read_text(encoding="utf8")
    if read("OriJobs").strip():
        raise ValueError("Unexpected parallel or logic experiment")
    perf = read("OriPerf")
    first, last, evidence = select(read("OriNative"), perf, pid, frames)
    report = analyze(perf, image, pid, first, last, by_worker=True,
                     local_symbols=LOCAL_SYMBOLS, halves=True)
    verify(report, first, last, evidence["host_tid"], digest)
    evidence["local_ranges"] = LOCAL_SYMBOLS.get(digest, ())
    report["conditions"] = evidence
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix", type=Path)
    parser.add_argument("pid", type=int)
    parser.add_argument("--frames", type=int, default=1200)
    parser.add_argument("--image", type=Path, default=Path("build/managed/apk/libunityboot.so"))
    parser.add_argument("--sha256", required=True, help="SHA-256 of the APK's uncompressed libboot.so")
    args = parser.parse_args()
    result = profile(args.prefix, args.pid, args.frames, args.image, args.sha256)
    output = Path(str(args.prefix)+f"rcpc-{args.frames}.json")
    output.write_text(json.dumps(result,indent=2),encoding="utf8")
    print(output, result["conditions"])
    for owner, group in result["workers"].items():
        print(owner, group["samples"], group["top_functions"][:8])
