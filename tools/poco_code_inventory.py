"""Count mapped entry points in the signed PGO-use Android library."""
import hashlib
import json
import re
import zipfile

from build import OUT, ROOT
from xml.etree.ElementTree import parse
from test_mobile_wide import library

HEADERS = {
    "UnityPlayer": OUT/"coverage/unity/funcs.h",
    "GameAssembly": OUT/"gameassembly/funcs.h",
    "launcher": OUT/"main/funcs.h",
}


def digest(stream):
    h = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1 << 20), b""):
        h.update(chunk)
    return h.hexdigest()


VERSION = parse(ROOT/"android/managed/AndroidManifest.xml").getroot().attrib["{http://schemas.android.com/apk/res/android}versionName"]


def inventory():
    apk = OUT/f"Ori-Diagnostico-{VERSION}-pgo-use.apk"
    with apk.open("rb") as src:
        report = dict(apk_sha256=digest(src), abi="arm64-v8a", modules={})
    with zipfile.ZipFile(apk) as package:
        report["libs"] = sorted(n for n in package.namelist() if n.endswith(".so"))
        with package.open("lib/arm64-v8a/libboot.so") as src:
            report["libboot_sha256"] = digest(src)
    with library("-pgo-use") as (data,sections,symbols):
        if hashlib.sha256(data).hexdigest() != report["libboot_sha256"]:
            raise ValueError("Local library differs from the APK")
        text = sections[b".text"]
        first, end = text[3], text[3] + text[5]
        seen = set()
        for module, path in HEADERS.items():
            names = set(re.findall(r"(?m)^void (F_[a-f0-9]+)\(CPU \*c\);", path.read_text()))
            if not names or names.intersection(seen):
                raise ValueError("Empty or overlapping declarations for " + module)
            seen.update(names)
            count = 0
            for name in names:
                addr, size = symbols.get(name, (0, 0))
                if size > 0 and addr % 4 == 0 and first <= addr < addr + size <= end:
                    count += 1
            report["modules"][module] = dict(declared=len(names), in_text=count)
    report["limitation"] = ("Counts mapped code entries only. It does not check semantic "
                            "equivalence, instruction coverage, dependencies or gameplay.")
    return report


if __name__ == "__main__":
    result = inventory()
    path = OUT/f"managed/coverage-{VERSION}-pgo-use.json"
    path.write_text(json.dumps(result,indent=2),encoding="utf8")
    print(result)
