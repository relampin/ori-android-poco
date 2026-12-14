"""Cross-check scene mesh buffers against supplied inputs and an OriAssets log."""
import argparse
import collections
import gc
import json
from pathlib import Path

from audit_preloads import OUT, PARTS, SUPPLIED, GAME, normalize, references, serialized
from poco_live import external_requests


def inspect_meshes(scenes):
    available = {n.lower(): GAME / path for n, (path, _) in SUPPLIED.items()}
    grouped = collections.defaultdict(list)
    skinned = collections.defaultdict(set)
    meshes = {}
    rows = {}
    for scene in scenes:
        rows[scene] = dict(meshes=0, external=0, missing=collections.Counter(),
                           skinned_refs=0, missing_skinned=collections.Counter(), unresolved=0)
        for name, oid in references(f"sharedassets{scene}.assets"):
            grouped[name].append((scene, oid))
    for i, (name, uses) in enumerate(sorted(grouped.items())):
        if name not in PARTS and name not in SUPPLIED:
            continue
        src = serialized(name)
        external = [name] + [normalize(e.path) for e in src.externals]
        for scene, oid in uses:
            obj = src.objects.get(oid)
            if obj is None:
                rows[scene]["unresolved"] += 1
                continue
            key = (name, oid)
            if obj.type.name == "SkinnedMeshRenderer":
                try:
                    ref = obj.read().m_Mesh
                except (EOFError, ValueError):
                    # Some renderer layouts differ from the generic Unity type tree.
                    # Never infer a mesh pointer by scanning for plausible IDs.
                    rows[scene]["unresolved"] += 1
                    continue
                if ref and ref.m_PathID:
                    if not 0 <= ref.m_FileID < len(external):
                        raise ValueError("Invalid renderer mesh index")
                    skinned[scene].add((external[ref.m_FileID], ref.m_PathID))
            if obj.type.name != "Mesh":
                continue
            row = rows[scene]
            row["meshes"] += 1
            if key not in meshes:
                stream = obj.read().m_StreamData
                meshes[key] = None
                if stream and stream.size:
                    file = available.get(normalize(stream.path))
                    end = stream.offset + stream.size
                    if stream.offset < 0 or stream.size < 0 or (file and end > file.stat().st_size):
                        raise ValueError("Invalid mesh extent in " + stream.path)
                    meshes[key] = (stream.path, stream.size, end, file is not None)
            entry = meshes[key]
            if entry:
                row["external"] += 1
                if not entry[3]:
                    row["missing"][entry[0]] += 1
        del src
        if i % 10 == 0:
            gc.collect()
    for scene, keys in skinned.items():
        row = rows[scene]
        row["skinned_refs"] = len(keys)
        for key in keys:
            if key not in meshes:
                row["unresolved"] += 1
            elif meshes[key] and not meshes[key][3]:
                row["missing_skinned"][meshes[key][0]] += 1
    streams = {}
    for entry in meshes.values():
        if not entry:
            continue
        name, size, end, supplied = entry
        rec = streams.setdefault(name, dict(supplied=supplied, distinct_meshes=0, bytes=0, extent=0))
        rec["distinct_meshes"] += 1
        rec["bytes"] += size
        rec["extent"] = max(rec["extent"], end)
    return rows, streams


def match_requests(rows, log):
    requested = external_requests(log)
    missing = set().union(*(row["missing"] for row in rows.values()))
    return dict(matches=[n for n in requested if n in missing],
                other_requests=[n for n in requested if n not in missing],
                only_preload=sorted(missing.difference(requested)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--out", type=Path, default=OUT / "managed/audit-218-mesh.json")
    args = parser.parse_args()
    text = args.log.read_text(encoding="utf8")
    if "open level70" not in text:
        raise ValueError("No prologue event in log")
    rows, streams = inspect_meshes([70, 296, 288])
    result = match_requests(rows, text.split("open level70", 1)[1])
    for scene, row in rows.items():
        print(scene, row["external"], "external references,", sum(row["missing"].values()),
              "missing in", len(row["missing"]), "files, skinned", row["skinned_refs"],
              "missing skinned", dict(row["missing_skinned"]), "unresolved", row["unresolved"])
    print("Matched opens", len(result["matches"]), "other opens", result["other_requests"],
          "preload only", result["only_preload"])
    result.update(scenes=rows, mesh_streams=streams, source_log=args.log.name,
                  scope="Direct Mesh objects and SkinnedMeshRenderer links from available preloads. "
                        "An open request does not establish visibility or control.")
    args.out.write_text(json.dumps(result, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
