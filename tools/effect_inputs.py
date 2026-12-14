"""Verify the supplied effects. Original and diagnostic audio stay outside the APK."""
import hashlib,io,json,sys,zipfile
from pathlib import Path
from build import LOCAL,OUT
from scene_bundle import ARCHIVE,manifest
NAME="sharedassets2.resource"
SOURCE_SHA="c34bbbba618126f53393da48b26dc63fc9ee4fe25a5007ff661b56cd772e24b7"
PREVIEW=OUT/"managed/inputs/ori-effects-v1.pcm"
REPORT=OUT/"managed/effects-0161.json"
metadata=OUT/"managed/inputs/verified-effects.json"

def inspect():
    sys.path.insert(0,str(LOCAL/"reader"))
    import UnityPy
    with zipfile.ZipFile(ARCHIVE) as z:
        raw=z.read("sharedassets2.assets")
        assert NAME not in z.namelist()
    sha=next(h for n,_,_,h in manifest() if n=="sharedassets2.assets")
    if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError("Input mismatch")
    env=UnityPy.Environment()
    src=env.load_file(io.BytesIO(raw),name="sharedassets2.assets")
    clips=[]
    for obj in src.objects.values():
        if obj.type.name!="AudioClip":continue
        clip=obj.read()
        ext=clip.m_Resource
        if ext.m_Source!=NAME:raise ValueError("Unexpected external reference")
        clips.append(dict(name=clip.m_Name,offset=ext.m_Offset,size=ext.m_Size,
                          channels=clip.m_Channels,sample_rate=clip.m_Frequency))
    clips.sort(key=lambda d:d["offset"])
    assert len(clips)==7 and clips[0]["offset"]==0
    assert all(a["offset"]+a["size"]==b["offset"] for a,b in zip(clips,clips[1:]))
    return clips

def registered():
    if not metadata.is_file():return {}
    entry=json.loads(metadata.read_text(encoding="utf8"))
    path=Path(entry["path"])
    if path.name!=NAME or not path.is_absolute() or entry["sha256"]!=SOURCE_SHA:raise ValueError("Effects metadata")
    return {NAME:(path,entry["sha256"])}

def decoded(raw,clips):
    if hashlib.sha256(raw).hexdigest()!=SOURCE_SHA:raise ValueError("Changed effect file")
    import wave,array
    sys.path.insert(0,str(LOCAL/"reader"))
    import fmod_toolkit
    for c in clips:
        pos,sz,ch=c["offset"],c["size"],c["channels"]
        section=raw[pos:pos+sz]
        if section[:4]!=b"FSB5" or len(section)!=sz:raise ValueError("Invalid FSB5 slice")
        files=fmod_toolkit.raw_to_wav(section,c["name"],ch,c["sample_rate"],convert_pcm_float=True)
        if len(files)!=1:raise ValueError("Unexpected number of samples")
        with wave.open(io.BytesIO(next(iter(files.values())))) as wav:
            if (wav.getnchannels()!=ch or ch not in (1,2) or wav.getsampwidth()!=2
                    or wav.getframerate()!=c["sample_rate"] or c["sample_rate"]!=44100):
                raise ValueError("Unrecognized effect format")
            n=wav.getnframes()
            pcm=array.array("h",wav.readframes(n))
        if sys.byteorder!="little":pcm.byteswap()
        if not 0<n<=88200 or len(pcm)!=n*ch or not any(pcm):raise ValueError("Invalid samples")
        yield c,pcm,n

def prepare(path):
    # Same linear interpolation and signed truncation as WinMM in android/audio_out.h.
    import array
    raw=path.read_bytes()
    bank=array.array("h")
    report=[]
    for c,pcm,n in decoded(raw,inspect()):
        ch=c["channels"]
        start=len(bank)//2
        for i in range((n*48000+44099)//44100):
            k,f=divmod(i*44100,48000)
            for channel in range(ch):
                a=pcm[k*ch+channel]
                delta=(pcm[min(k+1,n-1)*ch+channel]-a)*f
                bank.append(a+(delta//48000 if delta>=0 else -((-delta)//48000)))
            if ch==1:bank.append(bank[-1])
        report.append(dict(**c,source_frames=n,peak=max(abs(x) for x in pcm),start=start,end=len(bank)//2))
    if len(bank)>524288 or report[-1]["offset"]+report[-1]["size"]!=len(raw):
        raise ValueError("Unexpected preview size or input length")
    if sys.byteorder!="little":bank.byteswap()
    payload=bank.tobytes()
    sha=hashlib.sha256(payload).hexdigest()
    PREVIEW.parent.mkdir(exist_ok=True,parents=True)
    PREVIEW.write_bytes(payload)
    REPORT.write_text(json.dumps(dict(source_sha256=SOURCE_SHA,preview_sha256=sha,rate=48000,
                                  preview_bytes=len(payload),clips=report),indent=2),encoding="ascii")
    print("Verified seven external effects,",len(raw),"source bytes,",len(payload),"diagnostic bytes")
    return sha,[row["end"] for row in report]

def verified_preview():
    info=json.loads(REPORT.read_text(encoding="ascii"))
    sha=hashlib.sha256(PREVIEW.read_bytes()).hexdigest()
    if info["source_sha256"]!=SOURCE_SHA or sha!=info["preview_sha256"]:
        raise RuntimeError("Os dados do teste de som mudaram. Recompile o APK.")
    return sha

def stage_preview(phone,folder):
    sha=verified_preview()
    remote=folder+PREVIEW.name
    if PREVIEW.name not in phone("shell","ls","-1",folder).splitlines():
        phone("push",PREVIEW,remote)
    if phone("shell","sha256sum",remote).split()[0]!=sha:
        raise RuntimeError("Dados de teste de som divergentes no Poco. Arquivo preservado.")
    return PREVIEW.name

if __name__=="__main__":
    clips=inspect()
    required=clips[-1]["offset"]+clips[-1]["size"]
    print(len(clips),"external effect references,",required,"referenced bytes in",NAME)
    if sys.argv[1:]:
        if len(sys.argv)!=3 or sys.argv[1]!="--supplied":raise SystemExit("Expected --supplied <uploaded file>")
        path=Path(sys.argv[2]).resolve(strict=True)
        if path.name!=NAME or not required<=path.stat().st_size<=required+4095:raise SystemExit("Unexpected effect stream length")
        raw=path.read_bytes()
        if any(raw[c["offset"]:c["offset"]+4]!=b"FSB5" for c in clips) or any(raw[required:]):
            raise SystemExit("Review the format of the supplied effects before registering")
        entry=dict(path=str(path),sha256=hashlib.sha256(raw).hexdigest())
        if entry["sha256"]!=SOURCE_SHA:raise SystemExit("Unexpected effect file digest")
        metadata.parent.mkdir(exist_ok=True,parents=True)
        metadata.write_text(json.dumps(entry,indent=2),encoding="utf8")
        print("Registered external effect stream. Rebuild the APK for this hash.")
    sources=registered()
    if NAME in sources:prepare(sources[NAME][0])
    else:print("Metadata only. External file not registered.")
