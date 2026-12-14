"""Read-only dependencies from the supplied Unity installation, never inside the APK."""
import hashlib
from pathlib import Path
from build import OUT
from boot import GAME
FILES={
    "unity-default.bin": ("oriwotw_Data/Resources/unity default resources","15150be5e88a2675beec66f1217a31ecf4593628799e86689db8d4a9c43bc7e5"),
    "unity-extra.bin": ("oriwotw_Data/Resources/unity_builtin_extra","111ef75979909210f1719299b7227b32de6f641dc75b79454a12581aceadee93"),
    "unity-managers.bin": ("oriwotw_Data/globalgamemanagers.assets","63804da1a6a01e70f00fd882385c01e5cb9cf3b566dcd888722116b72ae68958"),
}
def generate(folder):
    result=["#pragma once",f"#define ENGINE_COUNT {len(FILES)}",
            "static const struct { const char *path; uint64_t size,mtime; } engine_files[ENGINE_COUNT]={"]
    for name,(rel,digest) in FILES.items():
        path=GAME/rel
        if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:raise RuntimeError("Build mismatch: "+rel)
        info=path.stat()
        guest='c:\\games\\'+rel.lower().replace('/','\\')
        import json
        result.append("{"+json.dumps(guest)+f",{info.st_size}u,{info.st_mtime_ns//100+116444736000000000}ull"+"},")
    result.append("};")
    (folder/"engine_files.h").write_text("\n".join(result)+"\n",encoding="ascii")
