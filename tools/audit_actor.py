"""Relate draw signatures to occlusion samples without treating missing data as zero."""
from pathlib import Path
import argparse
import json
import re

# First DWORD of the DXVK SHA-1 key, little endian.
MAIN = {"dc45c97c", "1d39f8f6", "85a4b315", "1d5bb719"}


def summarize(log, first_frame=1):
    rows = []
    windows = []
    row = None
    for line in log.splitlines():
        m = re.search(r"\bActor(Mesh|State|Coverage|Window) (.*)", line)
        if not m:
            continue
        rec = dict(re.findall(r"(\w+)=([^ ]+)", m[2]))
        frame = int(rec["frame"])
        if frame < first_frame:
            continue
        if m[1] == "Window":
            if frame - 199 >= first_frame:
                windows.append({k: int(v) for k, v in rec.items()})
        elif m[1] == "Mesh":
            row = {"frame": frame, "mesh": rec, "samples": None,
                   "main_material": rec["ps"] in MAIN, "body_indices": rec["ib"] == "d9c427ca"}
            rows.append(row)
        elif row and row["frame"] == frame:
            if m[1] == "State":
                row["state"] = rec
            elif m[1] == "Coverage":
                if rec["ps"] == row["mesh"]["ps"] and rec["hr"] == "0" and int(rec["samples"]) >= 0:
                    row["samples"] = int(rec["samples"])
                row = None
    identified = [r for r in rows if r["main_material"] and r["body_indices"]]
    complete = [r for r in identified if r["samples"] is not None]
    return {"from_frame": first_frame, "full_windows": len(windows),
            "indexed_draws": sum(r["indexed"] for r in windows),
            "matching_counts": sum(r["matched"] for r in windows),
            "candidate_draws_sampled": len(rows), "body_main_confirmed": len(identified),
            "coverage_unknown": len(identified) - len(complete),
            "coverage_nonzero": sum(r["samples"] > 0 for r in complete),
            "coverage_zero": sum(r["samples"] == 0 for r in complete),
            "windows": windows, "draws": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("log", type=Path)
    parser.add_argument("--from-frame", type=int, default=1)
    args = parser.parse_args()
    result = summarize(args.log.read_text(encoding="utf8"), args.from_frame)
    args.log.with_suffix(".actor.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    print({k: v for k, v in result.items() if not isinstance(v, list)})
