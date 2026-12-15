"""Profile the Unity thread using only complete frame intervals from one app process."""
from collections import Counter
import argparse
import hashlib
import json
from pathlib import Path
import re
from build import OUT
from poco_stall import resolve


def parse(log, pid, start, end):
    prefix = re.compile(r"\s" + str(pid) + r"\s+\d+ I OriPerf\s*:\s+(.+)")
    active = False
    samples = []
    ranges = []
    pending = []
    lost = 0
    last_seq = None
    for line in log.splitlines():
        match = prefix.search(line)
        if not match:
            continue
        line = match[1]
        if line.startswith("CpuTimer "):
            if active:
                raise ValueError("Process restarted")
            active = "enabled=1 " in line
        pc = re.fullmatch(r"CpuPc seq=(\d+) from=(\d+) to=(\d+) pc=((?:[0-9a-f]{1,8},)+)", line)
        stop = re.fullmatch(r"CpuEnd from=(\d+) to=(\d+) captured=(\d+) lost=(\d+)", line)
        if pc:
            seq, first, last = map(int, pc.groups()[:3])
            if first < start or last > end:
                continue
            if last_seq is not None and seq != last_seq + 1:
                raise ValueError("Missing or repeated sample packet")
            last_seq = seq
            pending.append((first, last, [int(s, 16) for s in pc[4][:-1].split(",")]))
        if stop:
            first, last, count, dropped = map(int, stop.groups())
            if first < start or last > end:
                continue
            if first > last or (ranges and first != ranges[-1][1]+1):
                raise ValueError("Discontinuous sample windows")
            if any((a,b) != (first,last) for a,b,_ in pending) or sum(len(v) for _,_,v in pending) != count:
                raise ValueError("Missing or mismatched sample data")
            samples.extend(value for _,_,block in pending for value in block)
            ranges.append((first, last))
            lost += dropped
            pending.clear()
    if not active or not samples or pending:
        raise ValueError("No valid timer or incomplete samples")
    return samples, ranges, lost


def chunks():
    units = {}
    for label, directory in [("unity",OUT/"coverage/unity"), ("assembly",OUT/"managed")]:
        for file in directory.glob("chunk_????.json"):
            name, addresses, *_ = json.loads(file.read_text(encoding="utf8"))
            for target in addresses:
                units["F_%x" % target] = (label, int(name.split("_")[1]))
    return units


def analyze(log, image, pid, start, end):
    samples, windows, lost = parse(log,pid,start,end)
    mapped = resolve(image,samples)
    funcs = Counter(mapped[pc].split("+",1)[0] if pc else "external" for pc in samples)
    units = chunks()
    module = Counter()
    costs = {"unity":Counter(), "assembly":Counter()}
    for symbol,n in funcs.items():
        if symbol in units:
            name,index = units[symbol]
            costs[name][index] += n
        else:
            name = symbol if symbol in ("external","local") else "runtime"
        module[name] += n
    with image.open("rb") as f:
        checksum = hashlib.sha256()
        for block in iter(lambda:f.read(1024*1024), b""):
            checksum.update(block)
        digest = checksum.hexdigest()
    return dict(pid=pid, from_frame=windows[0][0], to_frame=windows[-1][1],
                samples=len(samples), lost=lost, image_sha256=digest, categories=module,
                top_functions=funcs.most_common(200),
                units={key:cnt.most_common() for key,cnt in costs.items()})


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("log",type=Path)
    p.add_argument("pid",type=int)
    p.add_argument("first",type=int)
    p.add_argument("last",type=int)
    p.add_argument("--image", type=Path, default=OUT/"managed/apk/libunityboot.so")
    args=p.parse_args()
    result=analyze(args.log.read_text(encoding="utf8"),args.image,args.pid,args.first,args.last)
    out=args.log.with_suffix(".%s-%s.json" % (args.first,args.last))
    out.write_text(json.dumps(result,indent=2))
    print(result["samples"],result["lost"],result["categories"])
    print(result["top_functions"][:10])
    for key,value in result["units"].items():
        print(key,value[:12])
