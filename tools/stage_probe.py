"""Measure selected draws only. No pixel or constant-buffer dumps."""
import json,re,sys
from pathlib import Path

def focus(programs):
    fields={}
    for key,options in programs.items():
        if not re.fullmatch("[a-f0-9]{40}",key) or not options:continue
        def field(program):
            buffers=program.get("constants",{})
            if (program["shader"]=="Hidden/Uber Sein Post Processing" and
                buffers.get("0",{}).get("128")=="_Intensity"):return (0,128)
            if (program["shader"].startswith("Hidden/UberShader/") and
                buffers.get("1",{}).get("400")=="_Color"):return (1,400)
        choices={field(p) for p in options}
        if len(choices)==1 and None not in choices:fields[key]=choices.pop()
    return fields

def bindings(text):
    # DXVK records a state combination once. Do not infer its frame or
    # discard other variants observed with the same shader pair.
    result={}
    for line in text.splitlines():
        key=re.search(r"\bVk(Inputs|Descriptors) ps=([0-9a-f]{40}) vs=([0-9a-f]{40}) ",line)
        if not key:continue
        pair=result.setdefault(key[2],{}).setdefault(key[3],dict(PS=[],VS=[],descriptors=[]))
        if key[1]=="Inputs":
            row=re.search(r"\bstage=(VS|PS) undefinedInputs=([0-9a-f]{1,8})\b",line)
            if row and int(row[2],16) not in pair[row[1]]:pair[row[1]].append(int(row[2],16))
        else:
            row=re.search(r"\btotal=(\d+) missing=(\d+) (.*)",line)
            if not row or int(row[2])>int(row[1]):continue
            record=dict(total=int(row[1]),missing=int(row[2]))
            record.update({k:int(v,16) for k,v in re.findall(r"\b([vp]sMissing(?:Srv|Sampler|Cb))=([0-9a-f]{1,8})\b",row[3])})
            if len(record)==8 and record not in pair["descriptors"]:pair["descriptors"].append(record)
    return result

def full_frames(text):
    out={}
    for m in re.finditer(r"\bFullRGB frame=(\d+) phase=(Stage(?:Before|After|Relay) target=\d+ draw=\d+|PrePresent|FinalOutput) pixels=(\d+) lit=(\d+) inside=(\d+) litInside=(\d+) brightInside=(\d+) invalid=(\d+)\b",text):
        total,lit,inside,lit_inside,bright,invalid=map(int,m.groups()[2:])
        if not total or max(lit+invalid,inside)>total or lit_inside>min(lit,inside) or bright>lit_inside:continue
        data=dict(total=total,lit=lit,inside=inside,litInside=lit_inside,brightInside=bright,invalid=invalid)
        out.setdefault(int(m[1]),{}).setdefault(m[2],[]).append(data)
    return out

def summarize(text):
    results={}
    def record(f,t,d):
        return results.setdefault(int(f),{}).setdefault(t+"."+d,{"inputs":{}})
    meta={"BlurUV":("uv",("maxX","maxY","scaleX","scaleY","invalid")),
          "StageRange":("range",("slot","start","count","bytes")),
          "ProbeRelay":("experiment",("slot","submitted"))}
    for line in text.splitlines():
        info=re.search(r"\b(BlurUV|StageRange|ProbeRelay) frame=(\d+) target=(\d+) draw=(\d+) (.+)",line)
        if info:
            name,fields=meta[info[1]]
            row={k:int(v) for k,v in re.findall(r"\b(\w+)=(\d+)\b",info[5])}
            if set(row)==set(fields):record(*info.groups()[1:4])[name]=row
            continue
        cb=re.search(r"\bStageCB frame=(\d+) target=(\d+) draw=(\d+) slot=(\d+) bytes=(\d+) nonzero=(\d+) rgb=(-?\d+) alpha=(-?\d+)",line)
        if cb:
            record(*cb.groups()[:3])["cb"]=dict(zip(("slot","bytes","nonzero","rgb","alpha"),map(int,cb.groups()[3:])))
            continue
        m=re.search(r"\bStage(Input|Before|After|Relay) target=(\d+) draw=(\d+) (?:slot=(\d+) rt=[01] mips=\d+ )?frame=(\d+) ",line)
        if not m or (m[1]=="Input")!=(m[4] is not None):continue
        item=record(m[5],m[2],m[3])
        if "Region Stage" in line:
            roi=re.search(r"\bviewport=([\d,.-]+) inside=(\d+) litIn=(\d+) invalid11=(\d+)",line)
            if roi and int(roi[3])<=int(roi[2])<=9216 and int(roi[4])<=9216:
                name=m[1].lower()+(m[4] or "")
                item.setdefault("region",{})[name]=dict(viewport=roi[1],inside=int(roi[2]),lit=int(roi[3]),invalid11=int(roi[4]))
            continue
        sample=re.search(r"\blit=(\d+) different=(\d+) alpha=(\d+) samples=9216\b",line)
        val=None
        if sample and max(map(int,sample.groups()))<=9216 and (int(sample[1]) or not int(sample[2])):
            val=int(sample[1])
        if m[1]=="Input":item["inputs"][int(m[4])]=val
        else:item[m[1].lower()]=val
    for f,phases in full_frames(text).items():
        for phase,values in phases.items():
            m=re.fullmatch(r"Stage(Before|After|Relay) target=(\d+) draw=(\d+)",phase)
            if m and len(values)==1:
                record(f,m[2],m[3]).setdefault("full",{})[m[1].lower()]=values[0]
    return results

if __name__=="__main__":
    path=Path(sys.argv[1])
    raw=path.read_text(encoding="utf8")
    result=summarize(raw)
    for tag,rows in (("full",full_frames(raw)),("bindings",bindings(raw))):
        if rows:path.with_suffix("."+tag+".json").write_text(json.dumps(rows,indent=2),encoding="utf8")
    if not result:raise SystemExit("Sem leitura de etapas individuais.")
    path.with_suffix(".stages.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    for frame,draws in result.items():
        print(frame,len(draws),"draws",sum(d.get("after")==0 for d in draws.values()),"black")
