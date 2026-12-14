"""Compare the controlled ImageReader runs without inferring gameplay from colors."""
import json, re, sys
from pathlib import Path
from render_metrics import summarize
from poco_live import final_passes

def samples(progress,graphics):
    timeline=[]
    for match in re.finditer(r"Progress (\d+) \d+ \d+ \d+ \d+ .*?gpu=\[([0-9, ]+)\]",progress):
        values=match[2].split(",")
        if len(values)>5:timeline.append((int(match[1]),int(values[5])))
    passes=final_passes(graphics)
    meta=summarize(graphics)
    result={}
    for n in (3400,3800,4200,5500,6000):
        before=next((s for f,s in reversed(timeline) if f<=n),None)
        after=next((s for f,s in timeline if f>=n),None)
        scene=before if before==after and before else None
        p=meta.get(n,{})
        programs=p.get("programs",[])
        final=passes.get(n,[])
        # Preserve each draw and the preceding ScenePS separately. Loading
        # scenes can composite multiple overlays onto the same backbuffer.
        lines=[s.split("OriTextures: ")[-1] for s in graphics.splitlines() if s.strip()]
        keys=[lines[i-1] if i else "" for i,s in enumerate(lines) if s.startswith("FinalDraw frame="+str(n)+" ")]
        screen=[]
        for i,draw in enumerate(final):
            key=keys[i] if len(keys)==len(final) else ""
            record=next((r for r in programs if key.startswith(
                f"ScenePS frame={n} target={r['target']} draw={r['draw']} digest={r['digest']} ")),{})
            screen.append(dict(digest=record.get("digest"),target=record.get("target"),draw=record.get("draw"),
                active_rgb={j:draw["inputs"].get(j,{}).get("rgb") for j in record.get("active",[])},
                missing=record.get("missing"),stale=record.get("stale"),visible=draw["visible"],
                output_rgb=(draw["output"] or {}).get("rgb")))
        last=screen[-1] if screen else {}
        presents=re.findall(rf"\bPrePresent frame={n} size=\d+x\d+ fmt=\d+ lit=(\d+) different=\d+ alpha=\d+ samples=9216\b",graphics)
        present=int(presents[0]) if len(presents)==1 and int(presents[0])<=9216 else None
        result[n]=dict(scene=scene,bracket=[before,after],screen_draws=screen,digest=last.get("digest"),
            active_rgb=last.get("active_rgb",{}),missing=last.get("missing"),stale=last.get("stale"),
            visible=last.get("visible"),output_rgb=last.get("output_rgb"),present_rgb=present,
            programs=len(programs),**{k:v for k,v in p.items() if k!="programs"})
    return result

def compare(first,second):
    return [n for n,row in first.items() if n in second and row["scene"] and row["scene"]==second[n]["scene"]
            and all(x["present_rgb"] is not None and x["output_rgb"] is not None for x in [row,second[n]])]

def run(folder,version,fade):
    name=version+("-fade" if fade else "")
    text=(folder/f"surface-{name}.log").read_text(encoding="utf8")
    if ("Isolated title fade probe" in text)!=fade:raise ValueError("Unexpected mode")
    pid=re.search(r"(?m)^ProbePID (\d+)\s*$",text)[1]
    def log(tag):
        path=folder/"device-runs"/f"surface-{name}-{pid}-{tag}.log"
        return path.read_text(encoding="utf8") if path.is_file() else ""
    stats=re.findall(r"(?m)^Progress (\d+) (\d+) (\d+) (\d+) (\d+)",text)
    if not stats:raise ValueError("No progress")
    n,shaders,images,lit,varied=map(int,stats[-1])
    end=re.search(r"(?m)^Bounded (\d+) (\d+)\s*$",text)
    count=re.search(r"(?m)^Samples (\d+) (\d+) (\d+)\s*$",text)
    if count:images,lit,varied=map(int,count.groups())
    if end:n,shaders=map(int,end.groups())
    stop=re.findall(r"guest stop code=\d+ reason=(.*?) at=",log("OriUnwind"))
    return dict(pid=pid,temporary_fade_disabled=fade,last_frame=n,images=images,nonblack=lit,varied=varied,
                bounded_complete=bool(count and end and n>=6050),guest_stop=stop,gameplay_verified=False,
                frames=samples(text,log("OriTextures")))

if __name__=="__main__":
    folder=Path(__file__).resolve().parents[1]/"build/managed"
    version=sys.argv[1]
    if not re.fullmatch(r"\d+\.\d+\.\d+",version):raise SystemExit("Invalid version")
    a,b=[run(folder,version,fade) for fade in (False,True)]
    data=dict(version=version,control=a,fade=b,comparable_frames=compare(a["frames"],b["frames"]))
    output=folder/"device-runs"/f"surface-{version}-comparison.json"
    output.write_text(json.dumps(data,indent=2),encoding="utf8")
    print(output,data["comparable_frames"])
