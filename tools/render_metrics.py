"""Summarize shader and Vulkan measurements from an opt-in run. No raw image output."""
import json
import re
from pathlib import Path
import sys

def summarize(log):
    frames={}
    last_writer={}
    def data(frame):
        return frames.setdefault(frame,{})
    for line in log.splitlines():
        m=re.search(r"\bScenePS frame=(\d+) target=(\d+) draw=(\d+) digest=([0-9a-f]{40}) declared=([a-f0-9]{1,8}) bound=([a-f0-9]{1,8})\b",line)
        if m:
            frame,target,draw=map(int,m.groups()[:3])
            declared,bound=int(m[5],16),int(m[6],16)
            def slots(bits):return [i for i in range(32) if bits&(1<<i)]
            entry=dict(target=target,draw=draw,digest=m[4],
                active=slots(declared&bound),missing=slots(declared&~bound),stale=slots(bound&~declared))
            data(frame).setdefault("programs",[]).append(entry)
            ids=re.search(r"\bcb=([0-9a-f]{1,8}) dest=(\d+) sources=([0-9,=]*)",line)
            if ids:
                dest=int(ids[2])
                sources={int(slot):int(res) for slot,res in re.findall(r"(\d+)=(\d+),",ids[3])
                         if int(slot) in entry["active"] and 0<int(res)<=512}
                # This is the last *observed* draw per target, not proof of a dependency.
                # Clearing, copying and draws between samples can overwrite that target.
                writers=last_writer.setdefault(frame,{})
                entry.update(dest=dest,sources=sources,constant_slots=slots(int(ids[1],16)),
                    previous_sampled_writers={slot:writers[res] for slot,res in sources.items() if res in writers})
                if 0<dest<=512:writers[dest]=dict(target=target,draw=draw)
        m=re.search(r'\bPipelines frame=(\d+) ready=(\d+) invalid=(\d+) failed=(\d+)',line)
        if m:
            frame,ready,invalid,failed=map(int,m.groups())
            data(frame)["pipelines"]=dict(ready=ready,invalid=invalid,failed=failed)
        m=re.search(r'\bDiscardStats frame=(\d+) requested=(\d+) retained=(\d+)',line)
        if m:
            frame,calls,retained=map(int,m.groups())
            if retained<=calls:data(frame)["discards"]=dict(calls=calls,retained=retained)
        m=re.search(r'\bSceneDraw frame=(\d+) target=(\d+) draw=(\d+) slot=\d+ count=\d+ result=(\w+) visible=(-?\d+)',line)
        if m:
            coverage=data(int(m[1])).setdefault("draws",dict(visible=0,hidden=0,unknown=0))
            category={"1":"visible","0":"hidden"}.get(m[5]) if m[4]=="0" else None
            coverage[category or "unknown"]+=1
        m=re.search(r'\bShaderInput target=\d+ draw=\d+ slot=\d+ rt=([01]) mips=\d+ frame=(\d+) (.*)',line)
        if m:
            key="rendered" if m[1]=="1" else "source"
            stats=data(int(m[2])).setdefault(key,dict(black=0,uniform=0,varied=0,unknown=0))
            sample=re.search(r'\blit=(\d+) different=(\d+) alpha=(\d+) samples=(\d+)',m[3])
            if sample:
                lit,diff,alpha,total=map(int,sample.groups())
                if total>0 and max(lit,diff,alpha)<=total and (lit or not diff):
                    stats["varied" if diff else "uniform" if lit else "black"]+=1
                    continue
            stats["unknown"]+=1
    return frames

if __name__=="__main__":
    p=Path(sys.argv[1])
    results=summarize(p.read_text(encoding="utf8"))
    if not results:raise SystemExit("Sem dados de etapas.")
    print(json.dumps(results,indent=2))
