"""Join long game frames to fully covered scheduler windows on the POCO.

Use a separate diagnostic recording. Thread CPU and sleep totals cannot
measure GPU duration or identify a specific graphics pipeline.
"""
import argparse
import csv
from io import StringIO
import json
from pathlib import Path
import subprocess

from poco_trace_windows import slow_frames, match_executor
from poco_transition import analyze


def pipeline_windows(text, pid, tid, frames):
    """Sparse pre-Present counters bracket many frames, never just the stall."""
    from poco_workers import rows
    import re
    snapshots = []
    for owner, line in rows(text, pid, "OriTextures"):
        if not line.startswith("Pipelines "):
            continue
        parsed = re.fullmatch(r"Pipelines frame=(\d+) ready=(\d+) invalid=(\d+) failed=(\d+)", line)
        if owner != tid or not parsed:
            raise ValueError("Invalid graphics counters")
        current = tuple(map(int, parsed.groups()))
        if snapshots and (current[0] <= snapshots[-1][0] or
                          any(a < b for a, b in zip(current[1:], snapshots[-1][1:]))):
            raise ValueError("Non-monotonic graphics counters")
        snapshots.append(current)
    result = []
    for prev, nxt in zip(snapshots, snapshots[1:]):
        # A sample taken before Present(frame) is not an upper bound on its return.
        covered = [f for f in frames if prev[0] < f < nxt[0]]
        if covered:
            result.append(dict(first=prev[0], last=nxt[0], frames=sorted(covered),
                               ready=nxt[1]-prev[1], invalid=nxt[2]-prev[2], failed=nxt[3]-prev[3]))
    return result


def windows(raw, stalls, states, offset):
    """Keep only complete windows and list excluded frames explicitly."""
    by_frame = {item["frame"]: item for item in stalls}
    combined = []
    for row in match_executor(raw, states, offset):
        frame = row["frame"]
        if frame not in by_frame or "states_ms" not in row:
            continue
        io = by_frame[frame]
        if io["thread"] is None or io["thread"]["cpuUs"] != row["cpu_us"]:
            raise ValueError("Unmatched CPU sample")
        combined.append(dict(row, io={k: io[k] for k in
                            ("level", "reads", "bytes", "readUs", "presentUs")}))
    excluded = sorted(by_frame.keys() - {r["frame"] for r in combined})
    return sorted(combined, key=lambda r: -r["wall_us"]), excluded


def report(prefix, trace, processor, area=None):
    def read(suffix):
        return Path(prefix + suffix).read_text(encoding="utf8")

    def query(sql):
        data = subprocess.check_output([processor, "-Q", sql, trace],
                                       encoding="utf8", stderr=subprocess.PIPE)
        return list(csv.DictReader(StringIO(data)))

    config = json.loads(read("conditions.json"))
    pid, tid = int(config["pid"]), int(config["host_tid"])
    if not config["diagnostic"] or not config.get("direct_context"):
        raise ValueError("Expected a timed 0.20.50 run")
    native = read("OriNative.log")
    if area:
        sample = json.loads(area.read_text(encoding="utf8"))
        if not sample["confirmed"] or not sample["diagnostic"]:
            raise ValueError("Unconfirmed movement")
        first, last = sample["start"][0], sample["end"][0]
        perf = area.with_suffix(".log").read_text(encoding="utf8")
        header = next(line for line in native.splitlines() if "GuestLocal direct=" in line)
        native = header + "\n" + perf
    else:
        first, last = 0, config["start"]
        perf = read("OriPerf.log")
    data = analyze(native, perf, pid)
    if not data["timed"] or data["host"] != tid:
        raise ValueError("Executor mismatch")
    if query("SELECT name FROM stats WHERE severity='data_loss' AND value>0"):
        raise ValueError("Trace has data loss")
    offsets = [int(r["diff"]) for r in query(
        "SELECT ts-clock_value AS diff FROM clock_snapshot WHERE clock_name='MONOTONIC'")]
    if not offsets or max(offsets) - min(offsets) > 1_000_000:
        raise ValueError("Unstable time base")
    offset = sum(offsets) // len(offsets)
    scoped = f"""FROM thread_state s JOIN thread t USING(utid) JOIN process p USING(upid)
                 WHERE p.pid={pid} AND s.dur>0 AND p.name='com.poiopro.orinative'"""
    states = [(int(s["ts"]), int(s["finish"]), s["state"]) for s in query(f"""
        SELECT s.ts,s.ts+s.dur AS finish,s.state {scoped} AND t.tid={tid} ORDER BY s.ts""")]
    raw = slow_frames(perf, pid, tid, first, last)
    stalls = [r for r in data["stalls"] if first < r["frame"] <= last]
    seen, excluded = windows(raw, stalls, states, offset)
    if not seen:
        raise ValueError("No fully observed stalls")
    # Clip all CPU slices to the exact same game-frame boundaries.
    worst = seen[:12]
    values = []
    for row in worst:
        end = row["end_ns"] + offset
        values.append(f"({row['frame']},{end-row['wall_us']*1000},{end})")
        row["running_ms"] = []
    lookup = {r["frame"]: r for r in worst}
    for r in query(f"""
        WITH frames(frame,lo,hi) AS (VALUES {','.join(values)}),
          active AS (SELECT s.ts,s.ts+s.dur AS finish,t.name,t.tid {scoped}
                     AND s.state='Running')
        SELECT frame,tid,name,round(sum(min(finish,hi)-max(ts,lo))/1e6,3) AS ms
        FROM active JOIN frames ON ts<hi AND finish>lo
        GROUP BY frame,tid,name ORDER BY frame,ms DESC"""):
        lookup[int(r["frame"])]["running_ms"].append(
            dict(tid=int(r["tid"]), name=r["name"], ms=float(r["ms"])))
    brackets = pipeline_windows(read("OriTextures.log"), pid, tid, [r["frame"] for r in seen])
    return dict(pid=pid, host=tid, offset_ns=offset, excluded=excluded, stalls=seen,
                pipeline_windows=brackets)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix")
    parser.add_argument("trace", type=Path)
    parser.add_argument("--area", type=Path, help="JSON from a timed poco_area.py run")
    parser.add_argument("--processor", default=".local/ori-profile-tools/trace_processor_shell.exe")
    args = parser.parse_args()
    data = report(args.prefix, args.trace, args.processor, args.area)
    output = args.trace.with_suffix(".stalls.json")
    output.write_text(json.dumps(data, indent=2), encoding="utf8")
    print(len(data["stalls"]), "complete windows", output)
