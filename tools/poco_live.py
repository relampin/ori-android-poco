"""Summarize real foreground progress without treating pixel color as gameplay."""
import re
from scene_bundle import manifest
from managed_inputs import SUPPLIED

known={n.lower() for n in SUPPLIED}|{n.lower() for n,*_ in manifest()}
def external_requests(text,op="open",*,registered=None):
    if registered is None:registered=known
    if op not in ("open","stat"):raise ValueError("Unexpected operation")
    names=re.findall(r"\b"+op+r" ((?:sharedassets[0-9]{1,5}\.assets|resources\.assets|level[0-9]{1,5})(?:\.res[sg]?)?|sharedassets[0-9]{1,5}\.resource)\s*$",text,re.M|re.I)
    return list(dict.fromkeys(n for n in names if n.lower() not in registered))

def prologue_result(console,assets):
    """Identify requested levels separately from observed file opens and key delivery."""
    actions=[list(map(int,m)) for m in re.findall(r"(?m)^RouteKey (\d+) (\d+) (\d+) (\d+)$",console)]
    sequence=[(i,8 if i<4 else 70,k) for i,k in enumerate([13,13,13,13,27,40,13])]
    samples=re.findall(r"(?m)^Progress (\d+) .*? gpu=\[([0-9, -]+)\]$",console)
    frame=int(samples[-1][0]) if samples else -1
    last=list(map(int,samples[-1][1].split(","))) if samples else []
    valid=(len(last)==9 and last[8]==len(sequence)
           and [(i,l,k) for i,_,l,k in actions]==sequence
           and all(a[1]<b[1] for a,b in zip(actions,actions[1:]))
           and frame>actions[-1][1])
    anchor=re.search(r"(?m)\bopen level70$",assets)
    tail=assets[anchor.end():] if anchor else ""
    def levels(op):
        return list(dict.fromkeys(int(k) for k in re.findall(r"(?m)\b"+op+r" level(\d+)$",tail) if k!="70"))
    opened=levels("open")
    return dict(guest_keys=actions,commands_consumed=valid,last_sample_frame=frame,
                last_requested_level=last[5] if len(last)==9 else None,
                level_open_requests_after_70=opened,levels_checked_only=[n for n in levels("stat") if n not in opened],
                both_levels_requested={288,296}<=set(opened),unregistered_opens=external_requests(tail),
                gameplay_verified=False)

def final_passes(log):
    """Keep readbacks tied to one draw. Missing or unsupported input stays unknown."""
    groups={}
    draw=None
    for line in log.splitlines():
        head=re.search(r"\bFinalDraw frame=(\d+) slot=(\d+) count=(\d+) topology=(\d+)",line)
        if head:
            frame,slot,count,topology=map(int,head.groups())
            draw=dict(method=slot,count=count,topology=topology,inputs={},visible=None,output=None)
            groups.setdefault(frame,[]).append(draw)
            continue
        if draw is None:continue
        match=re.search(r"\b(FinalInput slot=(\d+)|FinalOutput) frame=(\d+) size=(\d+)x(\d+) fmt=(\d+) lit=(\d+) different=(\d+) alpha=(\d+) samples=(\d+)",line)
        if match:
            index=match[2]
            f,w,h,fmt,lit,diff,alpha,n=map(int,match.groups()[2:])
            if frame!=f or n!=9216 or max(lit,diff,alpha)>n or min(w,h)<1:continue
            item=dict(width=w,height=h,format=fmt,rgb=lit,varied=diff,alpha=alpha)
            if index is None:draw["output"]=item
            elif int(index)<16:draw["inputs"][int(index)]=item
        query=re.search(r"\bCoverage frame=(\d+) result=([0-9a-fA-F]+) visible=(-?\d+)",line)
        if query:
            if int(query[1])==frame and int(query[2],16)==0 and query[3] in ("0","1"):
                draw["visible"]=query[3]=="1"
            draw=None
    return groups

def frame_comparison(dxlog,androidlog):
    """Only compare matching frame IDs with successful reads on both sides."""
    dx={}
    for match in re.finditer(r"\bPrePresent frame=(\d+) size=(\d+)x(\d+) fmt=(\d+) lit=(\d+) different=(\d+) alpha=(\d+) samples=(\d+)",dxlog):
        frame,w,h,fmt,lit,varied,alpha,n=map(int,match.groups())
        if n!=9216 or max(lit,varied,alpha)>n or min(w,h)<1:continue
        dx[frame]=dict(frame=frame,width=w,height=h,format=fmt,rgb=lit,varied=varied,alpha=alpha)
    display={int(f):int(count) for count,f in re.findall(r"\bSurface 0 nonblack=(\d+) frame=(\d+)",androidlog) if int(count)<=576}
    pairs=[]
    for frame in sorted(dx.keys() & display.keys()):
        pairs.append({**dx[frame],"display_rgb":display[frame]})
    passes={}
    for frame,lit,different,n in re.findall(r"\bDrawTarget frame=(\d+) size=\d+x\d+ fmt=\d+ lit=(\d+) different=(\d+) alpha=\d+ samples=(\d+)",dxlog):
        if int(n)!=9216 or max(int(lit),int(different))>int(n):continue
        group=passes.setdefault(int(frame),dict(count=0,lit=0,varied=0))
        group["count"]+=1
        group["lit"]+=int(lit)>0
        group["varied"]+=int(different)>0
    return dict(backbuffer_samples=len(dx),display_samples=len(display),pairs=pairs,draw_targets=passes,final_draws=final_passes(dxlog),
                pre_present_lit_frames=[k for k,v in dx.items() if v["rgb"]],
                display_lit_frames=[k for k,v in display.items() if v],
                readback_failures=len(re.findall(r"\bPrePresent frame=\d+ error=",dxlog)))

class Progress:
    def __init__(self,previous=None):
        self.previous=previous
        self.start=None
        self.latest=None
        self.last_pss=None
        self.last_generation=None
        self.audio_state=None
        self.seen_color=self.passed=False
    def update(self,text):
        messages=[]
        opening=re.findall(r"\bProfile start=([012]) generation=(\d+)\b",text)
        if opening and self.start is None:
            origin,current=map(int,opening[-1])
            old=self.previous["generation"] if self.previous else None
            self.start=dict(generation=current,source=["new","disk","recovery"][origin],
                            previous=self.previous,comparison="unknown",game_save_verified=False)
            messages.append(["Novo perfil local.","Perfil reaberto do armazenamento local.",
                             "Perfil recuperado de uma cópia válida."][origin]+f" Geração {current}.")
            if old is not None and old>0:
                if current<old:
                    self.start["comparison"]="older"
                    messages.append(f"Atenção. A última geração registrada era {old}. Confira o progresso antes de salvar.")
                elif current==old:
                    self.start["comparison"]="same"
                    messages.append("O perfil tem a mesma geração da última medição. Confira o progresso em Continuar.")
                else:
                    self.start["comparison"]="newer"
                    messages.append(f"O perfil é mais recente que a última medição, de geração {old}.")
        profile=re.findall(r"Runtime profile=(-?\d+) audio_frames=(-?\d+)",text)
        if profile:
            generation,audio=map(int,profile[-1])
            if generation!=self.last_generation:
                self.last_generation=generation
                messages.append("Erro ao gravar o perfil no app." if generation<0 else f"Perfil local · geração {generation}")
            state=-1 if audio<0 else int(audio>0)
            if state!=self.audio_state:
                self.audio_state=state
                messages.append(["Aguardando áudio do jogo.","O jogo enviou áudio ao Android.","Falha na saída de áudio."][state])

        matches=re.findall(r"\bLive (\d+) (\d+) (\d+) (-?\d+) (\d+) (\d+) (-?\d+)",text)
        if matches:
            frame,shaders,pss,level,blocks,keys,lit=map(int,matches[-1])
            row=(frame,shaders,level,blocks,keys,lit)
            # Keep reporting large PSS changes even if rendering is stalled.
            if row!=self.latest or self.last_pss is None or abs(pss-self.last_pss)>=32*1024:
                self.latest=row
                self.last_pss=pss
                messages.append(f"Quadro {frame}  |  cena {level if level>=0 else '?'}  |  {shaders} shaders  |  PSS {pss//1024} MiB  |  BC7 {blocks} blocos  |  {keys} teclas recebidas")
            if frame>4260 and not self.passed:
                messages.append("Passou do quadro 4.260. Verifique se a cena terminou de carregar.")
                self.passed=True
            if lit>0 and not self.seen_color:
                messages.append("A tela do Unity mostrou cor. Confira o menu e teste direção e Espaço juntos.")
                self.seen_color=True
        return messages
