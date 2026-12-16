"""Profile the Unity thread using only complete frame intervals from one app process."""
from collections import Counter
import argparse
import hashlib
import json
from pathlib import Path
import re
from build import OUT
from poco_stall import resolve


def parse(log, pid, start, end, *, owners=None):
    prefix = re.compile(r"\s" + str(pid) + r"\s+(\d+) I OriPerf\s*:\s+(.+)")
    active = False
    timer_tid = None
    owner_packet = None
    tags = []
    samples = []
    ranges = []
    pending = []
    lost = 0
    last_seq = None
    for line in log.splitlines():
        match = prefix.search(line)
        if not match:
            continue
        host,line = int(match[1]),match[2]
        if line.startswith("CpuTimer "):
            if active:
                raise ValueError("Process restarted")
            active = "enabled=1 " in line
            timer_tid=host
        if owners is not None and line.startswith(("CpuPc ", "CpuOwners ", "CpuEnd ")):
            if not active or timer_tid!=host:
                raise ValueError("Unexpected sampler thread")
            if line.startswith("CpuOwners "):
                m=re.fullmatch(r"CpuOwners seq=(\d+) from=(\d+) to=(\d+) ids=((?:[0-9a-f]{1,16},)+)", line)
                if not m:raise ValueError("Malformed worker IDs")
                seq,first,last=map(int,m.groups()[:3])
                if first<start or last>end:continue
                if owner_packet is not None:raise ValueError("Unpaired worker IDs")
                owner_packet=(seq,first,last,[int(s,16) for s in m[4][:-1].split(",")])
                continue
        pc = re.fullmatch(r"CpuPc seq=(\d+) from=(\d+) to=(\d+) pc=((?:[0-9a-f]{1,8},)+)", line)
        stop = re.fullmatch(r"CpuEnd from=(\d+) to=(\d+) captured=(\d+) lost=(\d+)", line)
        if pc:
            seq, first, last = map(int, pc.groups()[:3])
            if first < start or last > end:
                continue
            if last_seq is not None and seq != last_seq + 1:
                raise ValueError("Missing or repeated sample packet")
            last_seq = seq
            values=[int(s,16) for s in pc[4][:-1].split(",")]
            if owners is not None:
                if (not owner_packet or owner_packet[:3]!=(seq,first,last)
                        or len(owner_packet[3])!=len(values)):
                    raise ValueError("Missing or mismatched worker IDs")
                for key in owner_packet[3]:
                    slot,tid=key & 0xffffffff,key>>32
                    if slot>=41 or not tid:
                        raise ValueError("Missing or invalid worker generation")
                    tags.append(f"{slot}/{tid}")
                owner_packet=None
            pending.append((first,last,values))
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
    if not active or not samples or pending or owner_packet is not None:
        raise ValueError("No valid timer or incomplete samples")
    if owners is not None:
        if len(tags)!=len(samples):raise ValueError("Worker sample count mismatch")
        owners.extend(tags)
    return samples, ranges, lost


def chunks():
    units = {}
    for label, directory in [("unity",OUT/"coverage/unity"), ("assembly",OUT/"managed")]:
        for file in directory.glob("chunk_????.json"):
            name, addresses, *_ = json.loads(file.read_text(encoding="utf8"))
            for target in addresses:
                units["F_%x" % target] = (label, int(name.split("_")[1]))
    return units


def worker_functions(samples,owners,mapped):
    groups={}
    locations={}
    for pc,owner in zip(samples,owners,strict=True):
        name=mapped[pc] if pc else "external"
        groups.setdefault(owner,Counter())[name.split("+",1)[0]]+=1
        locations.setdefault(owner,Counter())[name]+=1
    return {owner:dict(samples=sum(c.values()),top_functions=c.most_common(200),
                       top_locations=locations[owner].most_common(200))
            for owner,c in groups.items()}


def name_local_samples(mapped, ranges):
    """Name only unmapped offsets inside independently verified symbol bounds."""
    for pc in mapped:
        for start, stop, name in ranges:
            if start <= pc < stop:
                if mapped[pc] != f"local+0x{pc:x}":
                    raise ValueError("Local symbol overlaps an existing mapping")
                mapped[pc] = f"{name}+0x{pc-start:x}"


def analyze(log, image, pid, start, end, *, by_worker=False, local_symbols=None, halves=False):
    owners=[] if by_worker else None
    samples, windows, lost = parse(log,pid,start,end,owners=owners)
    mapped = resolve(image,samples)
    with image.open("rb") as f:
        checksum = hashlib.sha256()
        for block in iter(lambda:f.read(1024*1024), b""):
            checksum.update(block)
        digest = checksum.hexdigest()
    if local_symbols:
        name_local_samples(mapped, local_symbols.get(digest, ()))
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
    report=dict(pid=pid, from_frame=windows[0][0], to_frame=windows[-1][1],
                samples=len(samples), lost=lost, image_sha256=digest, categories=module,
                top_functions=funcs.most_common(200),
                units={key:cnt.most_common() for key,cnt in costs.items()})
    if by_worker:
        report["workers"]=worker_functions(samples,owners,mapped)
    if halves:
        if not by_worker or (end-start+1)%60:
            raise ValueError("Need two equal groups of complete worker windows")
        mid = (start+end)//2
        report["halves"] = []
        for a,b in ((start,mid), (mid+1,end)):
            labels = []
            pcs, ranges, dropped = parse(log,pid,a,b,owners=labels)
            if (ranges[0][0],ranges[-1][1]) != (a,b):
                raise ValueError("Incomplete half")
            report["halves"].append(dict(from_frame=a, to_frame=b, samples=len(pcs),
                                         lost=dropped, workers=worker_functions(pcs,labels,mapped)))
    return report


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("log",type=Path)
    p.add_argument("pid",type=int)
    p.add_argument("first",type=int)
    p.add_argument("last",type=int)
    p.add_argument("--image", type=Path, default=OUT/"managed/apk/libunityboot.so")
    p.add_argument("--by-worker",action="store_true",help="Require per-sample worker IDs from 0.20.40+")
    args=p.parse_args()
    result=analyze(args.log.read_text(encoding="utf8"),args.image,args.pid,args.first,args.last,by_worker=args.by_worker)
    suffix=".workers" if args.by_worker else ""
    out=args.log.with_suffix(".%s-%s%s.json" % (args.first,args.last,suffix))
    out.write_text(json.dumps(result,indent=2))
    print(result["samples"],result["lost"],result["categories"])
    print(result["top_functions"][:10])
    for owner,cost in result.get("workers",{}).items():
        print(owner,cost["samples"],cost["top_functions"][:8])
    for key,value in result["units"].items():
        print(key,value[:12])
