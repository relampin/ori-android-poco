"""Resolve library-relative stall samples using the current ARM64 diagnostic build."""
from pathlib import Path
from build import OUT
from collections import Counter
import mmap, re, struct, sys

def resolve(image, addresses):
    results = {0: "-"}
    with image.open("rb") as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as data:
        if data[:6]!=b"\x7fELF\x02\x01" or struct.unpack_from("<H",data,18)!=(183,):
            raise ValueError("Expected an ARM64 little-endian shared library")
        table,=struct.unpack_from("<Q",data,40)
        stride,count=struct.unpack_from("<HH",data,58)
        sections=[struct.unpack_from("<IIQQQQIIQQ",data,table+i*stride) for i in range(count)]
        symbols=next(row for row in sections if row[1]==11)
        names=sections[symbols[6]]
        pending=sorted(set(addresses)-{0})
        if not pending:return results
        import bisect
        for off in range(symbols[4],symbols[4]+symbols[5],symbols[9]):
            name,kind,_,_,start,size=struct.unpack_from("<IBBHQQ",data,off)
            if kind&15!=2 or not start or not size:continue
            index=bisect.bisect_left(pending,start)
            if index>=len(pending) or pending[index]>=start+size:continue
            pos=names[4]+name
            end=data.find(b"\0",pos,names[4]+names[5])
            if end<0:raise ValueError("Invalid symbol name")
            key=data[pos:end].decode("ascii","replace")
            while index<len(pending) and pending[index]<start+size:
                addr=pending.pop(index)
                results[addr]=f"{key}+0x{addr-start:x}"
            if not pending:break
        for addr in pending:results[addr]=f"local+0x{addr:x}"
    return results

def summarize(log):
    matches=re.findall(r"stall frame=(\d+) worker=(\d+) total=(\d+) switches=(\d+) guest=([0-9a-f]+) pc=([0-9a-f]+) lr=([0-9a-f]+) sample=(\d+) rc=(\d+)",log)
    if not matches:return []
    names=resolve(OUT/"managed/apk/libunityboot.so",(int(x,16) for row in matches for x in row[5:7]))
    totals=Counter()
    for frame,worker,total,switches,guest,pc,lr,n,rc in matches:
        totals[(frame,worker,total,switches,guest,names[int(pc,16)],names[int(lr,16)],rc)]+=1
    return [f"{n}x frame={frame} worker={w}/{total} switches={sw} guest={g} pc={pc} lr={lr} rc={rc}"
            for (frame,w,total,sw,g,pc,lr,rc),n in totals.most_common()]

if __name__=="__main__":
    log=Path(sys.argv[1]).read_text(encoding="utf8") if len(sys.argv)>1 else sys.stdin.read()
    for row in summarize(log):print(row)
