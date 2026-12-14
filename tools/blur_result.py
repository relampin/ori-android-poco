"""Reconcile the USB console and the per-process logcat trace of --inspect-blur."""
import json,re,sys
from pathlib import Path
from render_metrics import summarize as programs
from stage_probe import summarize,full_frames

BLUR="002aa93eaa7e2922ffaa18c96d995a1f6eace4f9"
POST="3fdccbac3cbb3f5046d8dadea5e1dd5dddb76a5f"
PLAN={(4200,BLUR):0,(5500,BLUR):0,(5500,POST):1}

def verify_end(console,record):
    def one(pattern):
        rows=re.findall(pattern,console,re.M)
        if len(rows)!=1:raise ValueError("Missing or duplicate console marker")
        return rows[0]
    pid=one(r"^ProbePID ([1-9]\d{0,7})$")
    counts=one(r"^Bounded (\d+) (\d+)$")+one(r"^Samples (\d+) (\d+) (\d+)$")
    keys=("last_frame","shaders","images","lit","varied")
    if not (record["confirmed_end"] and pid==record["pid"] and
            list(map(int,counts))==[record[k] for k in keys]):
        raise ValueError("USB and recovered Android counts disagree")

def check_relay(frame,key,draw):
    slot=PLAN.get((frame,key))
    event=draw.get("experiment")
    measured=draw.get("full",{}).get("relay")
    if slot is None:
        if event or measured:raise ValueError("Unexpected relay")
        return None
    if event!=dict(slot=slot,submitted=1) or not measured or measured["total"]!=921600:
        raise ValueError(f"Missing relay in frame {frame}, shader {key[:8]}")
    return measured["lit"]

def collect(text):
    steps,totals,observations=summarize(text),full_frames(text),programs(text)
    rows={}
    if len(re.findall(r"\bProbeRelay frame=",text))!=len(PLAN):raise ValueError("Unexpected relay count")
    for frame in (3800,4200,5500,6000):
        row={}
        for key,label,slot in ((BLUR,"blur",0),(POST,"post",1)):
            matches=[p for p in observations.get(frame,{}).get("programs",[]) if p["digest"]==key]
            if len(matches)!=1 or slot not in matches[0]["active"]:raise ValueError(f"Incomplete {label} event at {frame}")
            name="{target}.{draw}".format(**matches[0])
            sample=steps[frame][name]
            after=sample["full"]["after"]
            if after["total"]!=921600:raise ValueError("Incomplete surface")
            row[label]=dict(draw=name,input_grid_lit=sample["inputs"].get(slot),
                output_lit=after["lit"],relay_lit=check_relay(frame,key,sample),
                constant_range=sample.get("range"))
            if key==BLUR:row[label]["uv"]=sample.get("uv")
        for phase in ("FinalOutput","PrePresent"):
            counts=totals[frame].get(phase,[])
            if len(counts)>1:raise ValueError("Ambiguous final output")
            row[phase]=counts[0]["lit"] if counts and counts[0]["total"]==921600 else None
        rows[frame]=row
    return rows

if __name__=="__main__":
    recovery=Path(sys.argv[1])
    record=json.loads(recovery.read_text(encoding="utf8"))
    run=record["run"]
    if not re.fullmatch(r"\d+\.\d+\.\d+-blur",run):raise ValueError("Expected a blur probe")
    prefix=f"surface-{run}-{record['pid']}"
    if recovery.name!=prefix+"-recovery.json":raise ValueError("Unexpected capture path")
    verify_end((recovery.parent.parent/f"surface-{run}.log").read_text(encoding="utf8"),record)
    raw=(recovery.parent/(prefix+"-OriTextures.log")).read_text(encoding="utf8")
    rows=collect(raw)
    result=dict(**record,usb_matches_logcat=True,frames=rows)
    recovery.with_name(prefix+"-comparison.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    for frame,row in rows.items():
        print(frame,*(row[k]["relay_lit"] for k in ("blur","post")),row["FinalOutput"],row["PrePresent"])
