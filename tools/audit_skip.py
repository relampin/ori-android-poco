"""Resolve skip traces for the pinned IL2CPP v24 build, without loading the DLL."""
import argparse
import json
import struct
from hashlib import sha256
from pathlib import Path

from boot import GAME, META_SHA, METADATA, MODULES


def inspect(traces):
    filename, expected, guest, _ = MODULES["gameassembly"]
    dll = (GAME / filename).read_bytes()
    meta = (GAME / METADATA).read_bytes()
    if sha256(dll).hexdigest() != expected or sha256(meta).hexdigest() != META_SHA:
        raise ValueError("This method map is only valid for the supplied Steam build")
    if struct.unpack_from("<II", meta) != (0xFAB11BAF, 24):
        raise ValueError("Unexpected metadata header")

    def table(index):
        return struct.unpack_from("<II", meta, 8 + 8 * index)

    def string(index):
        start, size = table(2)
        if not 0 <= index < size:
            raise ValueError("Invalid string pool index")
        end = meta.index(b"\0", start + index, start + size)
        return meta[start + index:end].decode()

    # This exact pair of hashes pins the file offsets of the pointer tables.
    image_base = 0x180000000
    method_table = 56920448
    count, address = struct.unpack_from("<QQ", dll, 62556768)
    if count != 125878 or address != 0x18364A580:
        raise ValueError("Unexpected IL2CPP code registration")
    methods = {}
    offset, size = table(5)
    for i in range(offset, offset + size, 52):
        name, owner, _, _, _, idx = struct.unpack_from("<6i", meta, i)
        if idx < 0:
            continue
        if idx >= count or not 0 <= owner < table(19)[1] // 100:
            raise ValueError("Method index outside registration")
        fn, = struct.unpack_from("<Q", dll, method_table + idx * 8)
        klass, = struct.unpack_from("<I", meta, table(19)[0] + 100 * owner)
        methods.setdefault(fn - image_base + guest, []).append(string(klass) + "." + string(name))

    def label(addr):
        return methods.get(addr, [])

    def literal(slot):
        # Resolve the supplied build's literal slots through its metadata usage array.
        start, size = table(24)
        for dest, source in struct.iter_unpack("<II", meta[start:start + size]):
            if dest == slot and source >> 29 == 5:
                size, pos = struct.unpack_from("<II", meta, table(0)[0] + 8 * (source & 0x1fffffff))
                return meta[table(1)[0] + pos:table(1)[0] + pos + size].decode()
        raise ValueError("Missing string slot")

    def data(va, size):
        # IL2CPP code section of the pinned PE.
        offset = va - guest - 3121152
        if not 0 <= offset <= 49665024 - size:
            raise ValueError("Address outside IL2CPP code")
        return dll[3117056 + offset:3117056 + offset + size]

    def called_from(return_address):
        op, delta = struct.unpack("<Bi", data(return_address - 5, 5))
        if op != 0xe8:
            raise ValueError("Expected a direct call")
        return return_address + delta

    def check_literal(return_address, index, text):
        ref = data(return_address - 7, 7)
        slot_va = return_address + struct.unpack_from("<i", ref, 3)[0]
        ptr, = struct.unpack_from("<Q", dll, 55805232 + index * 8)
        if ref[:3] != b"\x48\x8b\x0d" and ref[:3] != b"\x48\x8b\x15":
            raise ValueError("Invalid metadata access")
        if slot_va - guest != ptr - image_base or literal(index) != text:
            raise ValueError("Unexpected bootstrap argument")
        return text

    checks = {
        0x1626c4b1f: "SoundListener.ResetTracking",
        0x16470cfec: "Wwise.get_WwiseDisabled",
        0x16470d015: "Wwise.get_Syncs",
        0x16470d01f: "Wwise.get_DefaultSoundListener",
        0x164710b1c: "WwiseBootstrap.ParseArgument",
        0x164710b4c: "Boolean.Parse",
        0x164710b77: "WwiseBootstrap.set_WwiseDisabled",
    }
    for ret, expected_method in checks.items():
        if label(called_from(ret)) != [expected_method]:
            raise ValueError("Unexpected method at " + hex(ret))
    # The conditional return when audio is disabled precedes the null guard.
    if data(0x16470cfec, 4) != bytes.fromhex("84 c0 75 5a") or data(0x16470d04f, 1) != b"\xc3":
        raise ValueError("Disable path changed")
    if data(0x16470d024, 9) != bytes.fromhex("48 8b 4b 20 48 85 c9 74 23"):
        raise ValueError("Unexpected null check")
    option = check_literal(0x164710b17, 71102, "disableAudio")
    separator = check_literal(0x1647122ee, 59020, "=")
    result = []
    for trace in traces:
        entries = [dict(call, methods=label(int(call["function"], 16))) for call in trace["calls"]]
        result.append(dict(trace, calls=entries))
    return dict(build=expected, metadata=META_SHA, traces=result, option=option + separator + "true",
                verified_calls={hex(pc): name for pc, name in checks.items()},
                observed_sync_null=any(call["function"] == "16470cf60" and call["pc"] == "16470d055"
                                       for trace in result for call in trace["calls"]))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("first_reads", type=Path)
    args = cli.parse_args()
    path = args.first_reads
    if not path.name.endswith("-first-reads.json"):
        raise ValueError("Expected a first-read report")
    report = inspect(json.loads(path.read_text(encoding="utf8"))["traces"])
    out = path.with_name(path.name.removesuffix("-first-reads.json") + "-skip-methods.json")
    out.write_text(json.dumps(report, indent=2), encoding="utf8")
    for trace in report["traces"]:
        print(trace["frame"], " <- ".join(c["methods"][0] for c in trace["calls"] if c["methods"]))
    print("Option", report["option"], "null guard observed", report["observed_sync_null"])
