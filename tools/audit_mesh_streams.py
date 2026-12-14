"""Cross-check scene mesh buffers against supplied inputs and an OriAssets log."""
import argparse
import collections
import gc
import json
import struct
from pathlib import Path

from audit_preloads import PARTS, SUPPLIED, GAME, normalize, references, serialized
from poco_live import external_requests


def renderer_pointer(obj,src):
    """Read the extended renderer layout in the supplied Unity 2018.4 files.

    The material vector starts at byte 72 instead of byte 64. Require exact
    array bounds, pointer types and tail length before accepting a mesh link.
    """
    if not str(obj.version).startswith("2018.4"):
        raise ValueError("unexpected renderer version")
    data=obj.get_raw_data()
    def count(pos,stride):
        n=struct.unpack_from("<i",data,pos)[0]
        if not 0<=n<=(len(data)-pos-4)//stride: raise ValueError("invalid array")
        return pos+4+n*stride
    def ref(pos,kind):
        f,p=struct.unpack_from("<iq",data,pos)
        if f<0 or f>len(src.externals) or (f and not p):raise ValueError("external")
        if not f and p and (p not in src.objects or src.objects[p].type.name!=kind):
            raise ValueError(kind)
        return f,p
    if not ref(0,"GameObject")[1]:raise ValueError("missing owner")
    material_end=count(72,12)
    for pos in range(76,material_end,12):ref(pos,"Material")
    mesh=material_end+56
    f,p=ref(mesh,"Mesh")
    end=count(mesh+12,12)
    for pos in range(mesh+16,end,12):ref(pos,"Transform")
    root=count(end,4)
    if root+40!=len(data) or data[root+36] not in (0,1):raise ValueError("footer")
    ref(root,"Transform")
    return f,p


def inspect_meshes(scenes, registered=None):
    available = {n.lower(): GAME / path for n, (path, _) in SUPPLIED.items()
                 if registered is None or n.lower() in registered}
    grouped = collections.defaultdict(list)
    skinned = collections.defaultdict(set)
    meshes = {}
    rows = {}
    for scene in scenes:
        rows[scene] = dict(meshes=0, external=0, missing=collections.Counter(),
                           renderers=0, extended_layout=0, skinned_refs=0, missing_skinned=collections.Counter(), unresolved=0)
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
                rows[scene]["renderers"] += 1
                try:
                    ref = obj.read().m_Mesh
                    fid, path_id = (ref.m_FileID, ref.m_PathID) if ref else (0, 0)
                except (EOFError, ValueError):
                    try:
                        fid, path_id = renderer_pointer(obj, src)
                    except (ValueError, struct.error):
                        rows[scene]["unresolved"] += 1
                        continue
                    rows[scene]["extended_layout"] += 1
                if path_id:
                    if not 0 <= fid < len(external):
                        raise ValueError("Invalid renderer mesh index")
                    skinned[scene].add((external[fid], path_id))
                else:
                    rows[scene]["unresolved"] += 1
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


def match_requests(rows, log, registered=None):
    requested = external_requests(log, registered=registered)
    missing = set().union(*(row["missing"] for row in rows.values()))
    return dict(matches=[n for n in requested if n in missing],
                other_requests=[n for n in requested if n not in missing],
                only_preload=sorted(missing.difference(requested)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, help="Use the external file set of a verified installation")
    args = parser.parse_args()
    text = args.log.read_text(encoding="utf8")
    if "open level70" not in text:
        raise ValueError("No prologue event in log")
    registered = None
    if args.receipt:
        receipt = json.loads(args.receipt.read_text(encoding="utf8"))
        registered = {n.lower() for n in receipt["scene_inputs"]}
        if not receipt.get("installed_verified") or not {"level70", "level296", "level288", "shared307.bin"} <= registered:
            raise ValueError("This installation did not include all three scenes")
        registered.update(n.lower() for n in PARTS)
    rows, streams = inspect_meshes([70, 296, 288], registered)
    result = match_requests(rows, text.split("open level70", 1)[1], registered)
    for scene, row in rows.items():
        print(scene, row["external"], "external references,", sum(row["missing"].values()),
              "missing in", len(row["missing"]), "files, skinned", row["skinned_refs"],
              "missing skinned", dict(row["missing_skinned"]), "unresolved", row["unresolved"])
    print("Matched opens", len(result["matches"]), "other opens", result["other_requests"],
          "preload only", result["only_preload"])
    result.update(scenes=rows, mesh_streams=streams, source_log=args.log.name,
                  receipt=args.receipt.name if args.receipt else None,
                  scope="Direct Mesh objects and SkinnedMeshRenderer links from available preloads. "
                        "An open request does not establish visibility or control.")
    args.out.write_text(json.dumps(result, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
