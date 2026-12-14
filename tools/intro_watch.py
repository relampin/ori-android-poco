"""Compare ImageReader logs by observable events. Print JSON, never contact the phone."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re


# Repeated on this build, but it is an exception, not a Unity activation callback.
ANCHOR = "managed=AudioDeviceOptions.OnEnable type=EntryPointNotFoundException hits=1"
COROUTINE = "managed=SetupCoroutine.InvokeMoveNext type=ArgumentNullException hits=1"
ROW = re.compile(r"(\d\d-\d\d \d\d:\d\d:\d\d\.\d{3})\s+(\d+)\s+\d+\s+[A-Z]\s+(\w+)\s*:\s*(.*)")
EXCEPTION = re.compile(r"frame=(\d+) (managed=[\w.<>]+ type=\w+ hits=\d+|"
                       r"catch=[\da-f]+ site=[\da-f]+ type=\w+ count=\d+)")


def identity(console, fade):
    pids = re.findall(r"^ProbePID ([1-9]\d{0,7})$", console, re.M)
    if len(pids) != 1 or console.splitlines().count("Isolated title fade probe") != int(fade):
        raise ValueError("Missing or ambiguous probe PID or fade mode")
    return pids[0]


def rows(text, pid, tag):
    for line in text.splitlines():
        match = ROW.fullmatch(line)
        if match and match[2] == pid and match[3] == tag:
            yield match[1], match[4]


def elapsed_ms(start, end):
    # Android threadtime omits the year. Reject ambiguous dates or clock jumps.
    try:
        a, b = (datetime.strptime("2000-"+s, "%Y-%m-%d %H:%M:%S.%f") for s in (start, end))
    except ValueError:
        return None
    ms = round((b-a).total_seconds()*1000)
    return ms if abs(ms) <= 900_000 else None


def observe(console, assets, unwind, *, fade):
    pid = identity(console, fade)
    requests = [(stamp, int(m[1])) for stamp, message in rows(assets, pid, "OriAssets")
                if (m := re.fullmatch(r"open level(\d+)", message))]
    first_title = next((time for time, level in requests if level == 3), None)
    events = {}
    for stamp, message in rows(unwind, pid, "OriUnwind"):
        match = EXCEPTION.fullmatch(message)
        if match:
            events.setdefault(match[2], []).append((stamp, int(match[1])))

    # hits and count are thresholds reported by eh_probe.h. Never sum the two.
    unique = {key: values[0] for key, values in events.items() if len(values) == 1}
    anchor = unique[ANCHOR][1] if ANCHOR in unique else None
    delta = None
    if first_title and COROUTINE in unique:
        delta = elapsed_ms(unique[COROUTINE][0], first_title)
    ends = re.findall(r"^Bounded (\d+) \d+$", console, re.M)
    samples = re.findall(r"^Samples (\d+) (\d+) (\d+)$", console, re.M)
    counts = None
    if len(samples) == 1:
        images, lit, varied = map(int, samples[0])
        if images and varied <= lit <= images:
            counts = dict(images=images, nonblack=lit, varied=varied)
    return dict(pid=pid, bounded_complete=len(ends) == 1 and int(ends[0]) >= 6050 and counts is not None,
                samples=counts, requested_levels=[level for _, level in requests],
                first_level3_request_minus_coroutine_ms=delta, anchor_frame=anchor,
                ambiguous_markers=[key for key in events if key not in unique],
                offsets={key: unique[key][1]-anchor if anchor is not None and key in unique else None
                         for key in events})


def compare(control, trial):
    a, b = control["offsets"], trial["offsets"]
    same = None
    if all(run["bounded_complete"] and run["requested_levels"] for run in (control, trial)):
        same = control["requested_levels"] == trial["requested_levels"]
    return dict(
        scene_activation=None, intro_finished=None,
        scope="Only recorded open requests and sampled exception counters. Neither confirms activation.",
        anchor=ANCHOR, offset_units="Present count relative to the exception, in control and fade order",
        control={k: v for k, v in control.items() if k != "offsets"},
        fade={k: v for k, v in trial.items() if k != "offsets"},
        same_recorded_requests=same,
        only_control=[key for key in a if key not in b],
        only_fade=[key for key in b if key not in a],
        exception_offsets={key: [a.get(key), b.get(key)] for key in a | b},
    )


def load(folder, version, fade):
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Invalid build version")
    run = "surface-"+version+("-fade" if fade else "")
    console = (folder/(run+".log")).read_text(encoding="utf8")
    pid = identity(console, fade)

    def log(tag):
        path = folder/"device-runs"/f"{run}-{pid}-{tag}.log"
        return path.read_text(encoding="utf8") if path.is_file() else ""

    return observe(console, log("OriAssets"), log("OriUnwind"), fade=fade)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", help="APK version, e.g. 0.20.9")
    version = parser.parse_args().version
    folder = Path(__file__).resolve().parents[1]/"build/managed"
    result = compare(load(folder, version, False), load(folder, version, True))
    print(json.dumps(dict(version=version, **result), indent=2))
