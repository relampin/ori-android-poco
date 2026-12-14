"""Summarize positive read counters and bounded EH traces for one POCO run."""
import argparse
import json
import re
from pathlib import Path

READ = re.compile(r"\bRead frame=(\d+) slot=(\d+) bytes=(\d+)$", re.M)
TRACE = re.compile(r"\bSkipTrace frame=(\d+) catch=([0-9a-f]+) index=(\d+) depth=(\d+) fn=([0-9a-f]+) pc=([0-9a-f]+)$", re.M)


def summarize(assets, unwind, slots, mesh_files):
    reads = {}
    for match in READ.findall(assets):
        frame, slot, size = map(int, match)
        if not 0 <= slot < len(slots) or size <= 0:
            raise ValueError("Invalid scene read counter")
        name = slots[slot]
        if name in reads:
            raise ValueError("Duplicate first read in a single run")
        reads[name] = dict(frame=frame, bytes=size)
    paths = {}
    for frame, handler, index, depth, fn, pc in TRACE.findall(unwind):
        key = int(frame), handler
        row = paths.setdefault(key, dict(frame=int(frame), handler=handler,
                                         depth=int(depth), calls=[]))
        if int(depth) != row["depth"]:
            raise ValueError("Changing unwind depth")
        row["calls"].append(dict(index=int(index), function=fn, pc=pc))
    for path in paths.values():
        path["complete"] = ([e["index"] for e in path["calls"]] == list(range(len(path["calls"])))
                            and len(path["calls"]) == path["depth"]
                            and path["calls"][-1]["function"] == path["handler"])
    unseen = [name for name in mesh_files if name not in reads]
    return dict(first_reads=reads, read_count=len(reads),
                levels_read=[int(n[5:]) for n in reads if re.fullmatch(r"level\d+", n)],
                mesh_reads=len(mesh_files) - len(unseen), mesh_streams_not_seen=unseen,
                traces=list(paths.values()), gameplay_verified=False)


def main():
    from managed_inputs import OPTIONAL, MESH_STREAMS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets", type=Path, help="OriAssets.log for one device process")
    parser.add_argument("receipt", type=Path, help="Verified installation receipt")
    args = parser.parse_args()
    receipt = json.loads(args.receipt.read_text(encoding="utf8"))
    if not receipt.get("installed_verified") or receipt["scene_inputs"] != OPTIONAL:
        raise ValueError("Scene slots do not match this installation")
    if not args.assets.name.endswith("-OriAssets.log"):
        raise ValueError("Expected a tagged run log")
    root = str(args.assets)[:-len("OriAssets.log")]
    result = summarize(args.assets.read_text(encoding="utf8"),
                       Path(root + "OriUnwind.log").read_text(encoding="utf8"),
                       OPTIONAL, MESH_STREAMS)
    result.update(version=receipt["version"], source=args.assets.name,
                  scope="First positive sampled byte total per slot. Not a full-file read or a render check.")
    Path(root + "first-reads.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    print("Positive read counters", result["read_count"], "levels", result["levels_read"])
    print("Mesh streams", result["mesh_reads"], "of", len(MESH_STREAMS))
    for path in result["traces"]:
        print("Handler", path["handler"], "complete", path["complete"], "frames", len(path["calls"]))


if __name__ == "__main__":
    main()
