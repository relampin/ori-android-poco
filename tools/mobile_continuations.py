"""Repair entry into a translated catch continuation with a backward edge."""
import hashlib
import re
import subprocess
from boot import FLAGS, SRC, OUT

TARGET = "163b6b5fa"
BODY_HASH = "ead0d9c3f1010393dc8d7825d26ebe4758790af8ffed65c4572f3fd487df72cf"


ENTRIES = {
    "1628a0117": ("0379", "0b2f21403b2aedd3c8ab17cb7994db854e049a772772bb8016b231e00948bdd0", "1628a0052", "1628a0124"),
    TARGET: ("0890", BODY_HASH, "163b6b50f", "163b6b640"),
    "162a413c3": ("0420", "acdcc743aef8d512b1ca2f4248a2195eedbdcec5e97169fad54519ebbac16800", "162a41385", "162a41405"),
    "162a41489": ("0420", "6aad69b525b9700f2cb3dcab77f81659141c3221f3a0e8a4054ef9e519cd850f", "162a41450", "162a414cb"),
}


def repair(unit, target=TARGET):
    _, expected, first, branch = ENTRIES[target]
    # The translator emits all reachable blocks in address order. On this
    # non-primary entry the first block is the *next* iteration of the loop.
    # Preserve every block and edge, explicitly enter at the catch target.
    signature = f"void F_{target}(CPU *c) {{"
    if unit.count(signature) != 1:
        raise ValueError("Unexpected continuation count")
    prologue = unit[:re.search(r"(?m)^void F_\w+\(CPU \*c\) \{", unit).start()]
    body = unit.split(signature, 1)[1].split("\n}", 1)[0]
    if hashlib.sha256(body.encode()).hexdigest() != expected:
        raise ValueError("Recheck continuation boundaries in this translation")
    head = f"\nL_{first}:;"
    after_jump = f"    goto L_{branch};\n"
    if target=="1628a0117":
        # Three jumps share this destination. Only the last precedes the reload.
        after_jump="L_1628a0115:;\n"+after_jump
    if body.count(head) != 1 or body.count(after_jump) != 1:
        raise ValueError("Ambiguous blocks")
    body = body.replace(head, "\n    goto resume_eh;" + head)
    body = body.replace(after_jump, after_jump + "resume_eh:;\n")
    return prologue + signature.replace(" F_", " __wrap_F_") + body + "\n}\n"


def build(dest):
    source = OUT / "managed"
    flags = []
    for target, (chunk, *_rest) in ENTRIES.items():
        src = dest / f"catch_entry_{target}.c"
        src.write_text(repair((source / f"chunk_{chunk}.c").read_text(), target))
        obj = src.with_suffix(".o")
        subprocess.run([*FLAGS, "-fhosted", "-fno-strict-aliasing", "-fwrapv",
                        "-ffp-contract=off", "-I", SRC, "-I", source,
                        "-c", src, "-o", obj], check=True)
        flags.extend([obj, f"-Wl,--wrap=F_{target}"])
    return flags
