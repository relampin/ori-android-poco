"""Compare two complete PID-filtered OriNative + OriProfile logcat histories."""
import argparse
import json
from pathlib import Path
import re
from poco_workers import rows


def session(text, pid):
    profile = [msg for _, msg in rows(text, pid, "OriProfile")]
    native = [msg for _, msg in rows(text, pid, "OriNative")]
    ready = [msg for msg in profile if msg.startswith("Ready ")]
    start = [msg for msg in native if msg.startswith("Profile start=")]
    if len(ready) != 1 or len(start) != 1:
        raise ValueError("Expected one profile opening")
    first = re.fullmatch(r"Ready generation=([1-9]\d*) recovered=0", ready[0])
    if not first or start[0] != "Profile start=1 generation=" + first[1]:
        raise ValueError("Expected existing profile without fallback")
    generation = initial = int(first[1])
    for msg in profile:
        if not msg.startswith("Checkpoint "):
            continue
        checkpoint = re.fullmatch(r"Checkpoint generation=(\d+) bytes=([1-9]\d*) success=1", msg)
        if not checkpoint or int(checkpoint[1]) != generation + 1:
            raise ValueError("Missing or unsuccessful checkpoint")
        generation += 1
    if any(msg.startswith("Runtime profile=-") for msg in native):
        raise ValueError("Runtime reported a save failure")
    return dict(pid=pid, opened=initial, last=generation, checkpoints=generation-initial)


def compare(before, after):
    if before["pid"] == after["pid"] or not before["checkpoints"]:
        raise ValueError("Expected a new process after at least one successful write")
    if before["last"] != after["opened"]:
        raise ValueError("Last saved generation did not match the next opening")
    return dict(saved=before, reopened=after, matching_generation=before["last"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("first", "second"):
        parser.add_argument(key+"_pid", type=int)
        parser.add_argument(key+"_log", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(session(args.first_log.read_text(encoding="utf8"), args.first_pid),
                             session(args.second_log.read_text(encoding="utf8"), args.second_pid)), indent=2))
