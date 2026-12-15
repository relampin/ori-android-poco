"""Sample only this game's SurfaceView buffers outside performance windows."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import time
from poco_frames import ADB, PACKAGE


def snapshot(raw, pid):
    lines = raw.splitlines()
    if not lines or lines[0] != str(pid):
        raise ValueError("Process changed")
    if len(lines) < 2 or not re.search(rf"\s{pid}\s+\d+ I OriNative: Live ",lines[1]):
        raise ValueError("Missing frame anchor")
    found = set()
    layers = set()
    for line in lines[2:]:
        match = re.search(rf"name:([^ ]+) SurfaceView\[{re.escape(PACKAGE)}/.*?id:(\d+), size:([^,]+), w/h:([^,]+),",line)
        if match:
            layers.add(match[1])
            found.add(match.groups()[1:])
    if len(layers) != 1 or not found:
        raise ValueError("Missing or ambiguous SurfaceView")
    return dict(sample=time.time(),live=lines[1],layer=layers.pop(),buffers=sorted(found))


def capture(serial, pid, count, path):
    if not 2 <= count <= 20:
        raise ValueError("Choose 2 to 20 samples")
    query = (f"pidof {PACKAGE};logcat --pid={pid} -d -s OriNative:I|grep 'Live '|tail -1; "
             f"dumpsys SurfaceFlinger |grep -F 'SurfaceView[{PACKAGE}/' |grep -F 'id:' |grep 'w/h:'")
    rows = []
    for i in range(count):
        if i:
            time.sleep(.7)
        raw = subprocess.check_output([ADB,"-s",serial,"shell",query],
                                      encoding="utf8",errors="replace",timeout=15)
        rows.append(snapshot(raw,pid))
        if rows[-1]["layer"] != rows[0]["layer"]:
            raise ValueError("SurfaceView changed")
    ids = {b[0] for row in rows for b in row["buffers"]}
    sizes = {b[2] for row in rows for b in row["buffers"]}
    with path.open("x",encoding="utf8") as f:
        json.dump(rows,f,indent=2)
    print(len(rows),"snapshots,",len(ids),"distinct IDs, dimensions",sorted(sizes))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file",type=Path)
    parser.add_argument("pid",type=int)
    parser.add_argument("--serial",required=True)
    parser.add_argument("--count",type=int,default=6)
    args = parser.parse_args()
    capture(args.serial,args.pid,args.count,args.file)
