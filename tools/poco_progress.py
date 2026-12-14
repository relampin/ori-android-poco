"""Collect only our numeric measurements and the last interrupted app run."""
from pathlib import Path
from build import OUT
from phone_test import device
import subprocess,re,csv,json

NAME=re.compile(r"ori-progress-\d+\.\d+\.\d+-\d{13}-\d{1,8}\.csv")
HEADER="elapsed_ms,frames,shaders,pss_kib,lit_samples,finished"
ROW=re.compile(r"\d{1,12},\d{1,10},\d{1,10},\d{1,12},(?:-1|\d{1,3}),[01]")
GRAPHICS=HEADER+",vk_alloc_kib,vk_used_kib,vk_peak_kib,vk_released_kib,shader_cache_kib,requested_level,scene_read_kib,max_lit_samples"
GRAPHICS_ROW=re.compile(ROW.pattern+r"(?:,\d{1,14}){5},(?:-1|\d{1,4}),\d{1,14},(?:-1|\d{1,3})")
MOBILE=GRAPHICS+",bc7_blocks,keys_consumed"
MOBILE_ROW=re.compile(GRAPHICS_ROW.pattern+r"(?:,\d{1,16}){2}")
RUNTIME=MOBILE+",profile_generation,audio_frames"
RUNTIME_ROW=re.compile(MOBILE_ROW.pattern+r"(?:,(?:-1|\d{1,18})){2}")
PACKAGE="com.poiopro.orinative"

def parse_table(text):
    lines=text.splitlines()
    if not lines or lines[0] not in (HEADER,GRAPHICS,MOBILE,RUNTIME) or len(lines)>3601:return None
    pattern={HEADER:ROW,GRAPHICS:GRAPHICS_ROW,MOBILE:MOBILE_ROW,RUNTIME:RUNTIME_ROW}[lines[0]]
    if len(lines)>1 and not pattern.fullmatch(lines[-1]):lines.pop()
    if len(lines)<2 or not all(pattern.fullmatch(row) for row in lines[1:]):return None
    previous=-1
    for row in lines[1:]:
        numbers=list(map(int,row.split(",")))
        if numbers[0]<previous or numbers[4]>576:return None
        if len(numbers)>6 and (numbers[13]>576 or numbers[13]<numbers[4]):return None
        previous=numbers[0]
    return "\n".join(lines)+"\n"

def summarize(data):
    rows=[{k:int(v) for k,v in r.items()} for r in csv.DictReader(data.splitlines())]
    result=dict(rows=len(rows),last=rows[-1],gameplay_verified=False,
                peak_pss_kib=max(r["pss_kib"] for r in rows),
                first_color_ms=next((r["elapsed_ms"] for r in rows if r.get("max_lit_samples",r["lit_samples"])>0),None))
    if "vk_alloc_kib" in rows[-1]:
        result["requested_levels"]=list(dict.fromkeys(r["requested_level"] for r in rows if r["requested_level"]>=0))
        # A requested level is a marker, not proof the scene finished loading.
        # Keep separate runs separate, and use allocated/used now, not lifetime peak.
        windows={level:[] for level in (304,305,2,3,4,5,302,303,8)}
        for level in result["requested_levels"]:windows.setdefault(level,[])
        for i,r in enumerate(rows):
            level=r["requested_level"]
            if level not in windows:continue
            spans=windows[level]
            if not i or rows[i-1]["requested_level"]!=level:
                spans.append(dict(start_ms=r["elapsed_ms"],first_frame=r["frames"],
                                  initial_pss_kib=r["pss_kib"],peak_pss_kib=0,peak_alloc_kib=0,
                                  peak_used_kib=0,samples=0))
            span=spans[-1]
            span["samples"]+=1
            span.update(last_ms=r["elapsed_ms"],last_frame=r["frames"],last_pss_kib=r["pss_kib"],
                        peak_pss_kib=max(span["peak_pss_kib"],r["pss_kib"]),
                        peak_alloc_kib=max(span["peak_alloc_kib"],r["vk_alloc_kib"]),
                        peak_used_kib=max(span["peak_used_kib"],r["vk_used_kib"]))
        for level,spans in windows.items():result[f"level{level}_samples"]=spans
        result["peak_vk_kib"]=max(r["vk_peak_kib"] for r in rows)
        result["peak_shader_cache_kib"]=max(r["shader_cache_kib"] for r in rows)
    if "bc7_blocks" in rows[-1]:
        result["bc7_blocks"]=rows[-1]["bc7_blocks"]
        result["keys_consumed"]=rows[-1]["keys_consumed"]
        result["passed_frame_4260"]=any(r["frames"]>4260 for r in rows)
    if "audio_frames" in rows[-1]:
        result["game_audio_frames"]=max(0,max(r["audio_frames"] for r in rows))
        result["audio_error"]=any(r["audio_frames"]<0 for r in rows)
        result["profile_error"]=any(r["profile_generation"]<0 for r in rows)
        result["last_profile_generation"]=rows[-1]["profile_generation"]
    return result

def preserve_log(path,records):
    # Android logcat eventually drops the beginning of a run. Keep previously
    # observed messages while avoiding duplicates from overlapping snapshots.
    from collections import Counter
    if not records:return
    old=path.read_text(encoding="utf8").splitlines() if path.is_file() else []
    if not old or records[:len(old)]==old:
        merged=records
    else:
        counts=Counter(old)
        merged=list(old)
        for line in records:
            if counts[line]>0:counts[line]-=1
            else:merged.append(line)
    if merged!=old:path.write_text("\n".join(merged),encoding="utf8")

PROBE_TAGS=("OriTextures","OriUnwind","OriAudio","OriAssets","OriSurface")

def read_probe_stream(stream,path,started):
    """Write each line before waiting on the next USB read, even for an interrupted run."""
    pid=None
    with path.open("w",encoding="utf8") as f:
        for line in stream:
            f.write(line)
            f.flush()
            m=re.fullmatch(r"ProbePID ([1-9]\d{0,7})\s*",line)
            if not pid and m:
                pid=m[1]
                started(pid)
    return path.read_text(encoding="utf8").strip()+"\n"

def save_probe_logs(folder,run,pid,raw):
    if not re.fullmatch(r"[1-9]\d{0,7}",pid) or not re.fullmatch(r"\d+\.\d+\.\d+(?:-(?:fade|blur|prologue))?",run):
        raise ValueError("Invalid probe identifier")
    lines={tag:[] for tag in PROBE_TAGS}
    for line in raw.splitlines():
        m=re.match(r"^\d\d-\d\d \d\d:\d\d:\d\d\.\d+\s+(\d+)\s+\d+\s+[A-Z]\s+(\w+)\s*:",line)
        if m and m[1]==pid and m[2] in lines:lines[m[2]].append(line)
    for tag,rows in lines.items():
        preserve_log(folder/f"surface-{run}-{pid}-{tag}.log",rows)

def collect(phone,folder):
    dest=OUT/"managed/device-runs"
    dest.mkdir(parents=True,exist_ok=True)
    previous=None
    names=phone("shell","ls","-1",folder).splitlines()
    for name in sorted(n for n in names if NAME.fullmatch(n)):
        data=parse_table(phone("shell","head","-c","1048576",folder+name))
        if not data:continue
        path=dest/name
        if data.startswith(RUNTIME+"\n"):
            timestamp=int(name.rsplit("-",2)[1])
            if previous is None or timestamp>previous["timestamp"]:
                previous={"timestamp":timestamp,"source":name,
                          "generation":summarize(data)["last_profile_generation"]}
        if not path.is_file() or len(data.splitlines())>=len(path.read_text().splitlines()):
            path.write_text(data,encoding="ascii")
            summary=summarize(data)
            path.with_suffix(".json").write_text(json.dumps(summary,indent=2),encoding="ascii")
            for span in summary.get("level304_samples",[]):
                print("Após o pedido da cena 304, quadros",span["first_frame"],"a",span["last_frame"],
                      "| pico PSS",span["peak_pss_kib"]//1024,"MiB | pico Vulkan em uso",span["peak_used_kib"]//1024,"MiB")
        print("Registro do Poco",name,data.splitlines()[-1])
    marker=OUT/"managed/last-usb-run.txt"
    if not marker.is_file():return previous
    match=re.fullmatch(r"(\d+\.\d+\.\d+) (\d{1,8})",marker.read_text().strip())
    if not match:return previous
    version,pid=match.groups()
    prefix="apk-"+version+"-"+pid
    for tag in ("OriNative","OriAssets","OriTextures","OriProfile","OriAudio","OriUnwind"):
        text=phone("logcat","--pid",pid,"-d","-s",tag+":I")
        records=[l for l in text.splitlines() if " "+tag+":" in l or " "+tag+" " in l]
        preserve_log(dest/(prefix+"-"+tag+".log"),records)
    history=phone("shell","dumpsys","activity","exit-info",PACKAGE)
    info=next((r for r in history.split("ApplicationExitInfo #") if " pid="+pid+" " in r and "process="+PACKAGE+" " in r),None)
    if info:
        (dest/(prefix+"-exit.log")).write_text(info.strip(),encoding="utf8")
        print("Sa\u00edda da execu\u00e7\u00e3o anterior",info.strip()[:360])
    return previous

if __name__=="__main__":
    phone,report=device()
    if report["model"]!="2311DRK48I":raise SystemExit("Modelo diferente do Poco X6 Pro.")
    collect(phone,"/sdcard/Android/data/"+PACKAGE+"/files/")
