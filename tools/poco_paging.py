"""Compare app page faults and device-wide paging while the save loads."""
import json
from pathlib import Path
import re


def probe(pid):
    if type(pid) is not int or pid <= 0:
        raise ValueError("Invalid PID")
    return f"""cat /proc/{pid}/stat
cut -d' ' -f1 /proc/uptime
getconf PAGESIZE
grep -E '^(VmRSS|VmSwap):' /proc/{pid}/status
grep '^MemAvailable:' /proc/meminfo
grep -E '^(pswpin|pswpout|pgmajfault) ' /proc/vmstat"""


def sample(raw, pid):
    lines=raw.splitlines()
    if len(lines)!=9 or not lines[0].startswith(f"{pid} ("):
        raise ValueError("Incomplete memory sample")
    # Field 2 (comm) may contain spaces and parentheses. Field 3 is state.
    fields=lines[0].rsplit(") ",1)[1].split()
    row=dict(pid=pid, start=int(fields[19]), app_major=int(fields[9]),
             uptime=float(lines[1]), page_bytes=int(lines[2]))
    for line in lines[3:]:
        match=re.fullmatch(r"(VmRSS|VmSwap|MemAvailable):\s+(\d+) kB",line)
        if not match:
            match=re.fullmatch(r"(pswpin|pswpout|pgmajfault) (\d+)",line)
        if not match or match[1] in row:
            raise ValueError("Missing or repeated memory counter")
        row[match[1]]=int(match[2])
    if row["page_bytes"] not in (4096,16384,65536):
        raise ValueError("Unknown page size")
    return row


def interval(a,b):
    if any(a[k]!=b[k] for k in ("pid","start","page_bytes")) or b["uptime"]<=a["uptime"]:
        raise ValueError("Changed session or clock")
    d={k:b[k]-a[k] for k in ("app_major","pswpin","pswpout","pgmajfault")}
    if min(d.values())<0:
        raise ValueError("Memory counter decreased")
    mib=a["page_bytes"]/(1<<20)
    return dict(seconds=round(b["uptime"]-a["uptime"],3),
                device_swap_in_mib=round(d["pswpin"]*mib,3),
                device_swap_out_mib=round(d["pswpout"]*mib,3),
                device_major_faults=d["pgmajfault"], app_major_faults=d["app_major"])


def record(shell,pid,path):
    row=sample(shell(probe(pid)),pid)
    with Path(path).open("a",encoding="utf8") as f:
        f.write(json.dumps(row)+"\n")


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples",type=Path)
    rows=[json.loads(x) for x in parser.parse_args().samples.read_text().splitlines()]
    if len(rows)<2:
        parser.error("At least two samples are required")
    for a,b in zip(rows,rows[1:]):
        interval(a,b)
    print(json.dumps(interval(rows[0],rows[-1]),indent=2))
