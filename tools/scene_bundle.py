"""Verify the supplied scene archive and concatenate its original byte ranges."""
from pathlib import Path
import hashlib, re, zipfile
from build import OUT, ROOT
from boot import GAME

ARCHIVE=GAME/"oriwotw_Data/sharedassets140.zip"
ARCHIVE_SHA="9b162a33fac38bfaf4ed1ca3a70dcd7cbc553f01902c061c75c13bd2035b35da"
PACK=OUT/"managed/inputs/shared307.bin"
PACK_SHA="2e47dc0cf1c94336bb39fdc22a037ce26e29e1067e6d8a53c4dd4b18011267a2"

def manifest():
    data=(ROOT/"android/shared307.inc").read_text(encoding="ascii")
    entries=re.findall(r'SHARED\((\d+),(\d+),(\d+),"([a-f0-9]{64})"\)',data)
    if len(entries)!=253 or len({x[0] for x in entries})!=len(entries):
        raise ValueError("Invalid manifest")
    return [("sharedassets"+n+".assets",int(start),int(size),sha) for n,start,size,sha in entries]

def ensure_bundle():
    if PACK.is_file():return # checked by the caller against PACK_SHA before use
    with ARCHIVE.open("rb") as src:
        digest=hashlib.sha256()
        for data in iter(lambda:src.read(1048576),b""):digest.update(data)
    if digest.hexdigest()!=ARCHIVE_SHA:raise ValueError("Archive mismatch")
    files=manifest()
    PACK.parent.mkdir(parents=True,exist_ok=True)
    tmp=PACK.with_suffix(".partial")
    try:
        with zipfile.ZipFile(ARCHIVE) as src,tmp.open("xb") as dest:
            if sorted(src.namelist())!=sorted(n for n,_,_,_ in files):raise ValueError("Unexpected entries")
            for name,start,size,sha in files:
                if src.getinfo(name).file_size!=size or dest.tell()!=start:raise ValueError(name)
                data=src.read(name)
                if hashlib.sha256(data).hexdigest()!=sha:raise ValueError(name)
                dest.write(data)
        tmp.replace(PACK)
    finally:
        if tmp.exists():tmp.unlink()
