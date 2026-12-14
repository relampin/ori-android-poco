"""Recover only this diagnostic process after an interrupted USB read."""
from tempfile import TemporaryDirectory
from pathlib import Path
from recover_surface import merge

with TemporaryDirectory() as tmp:
    base=Path(tmp)
    name="surface-0.20.10-775"
    first="12-14 12:00:00.001   775  778 I OriSurface: Progress 12 456 9 0 0"
    later="12-14 12:03:00.001   775  778 I OriSurface: Progress 4500 45678 4192 0 0"
    texture="12-14 12:02:59.800   775  779 I OriTextures: StageAfter target=36 draw=1 frame=4200 size=1280x720"
    saved=base/(name+"-OriSurface.log")
    saved.write_text(first,encoding="utf8")
    raw="\n".join([first,later,texture,texture.replace("StageAfter","Region StageAfter"),later.replace("12:03","13:03"),texture.replace(" 775"," 776"),
                   texture.replace("12:02","11:59"),later.replace("OriSurface","Other"),"not a log"])
    for _ in range(2):
        result=merge(base,"0.20.10","775",raw)
        assert result["last_frame"]==4500 and result["images"]==4192
        assert not result["confirmed_end"] and result["stage_lines"]==1
        assert saved.read_text().splitlines()==[first,later]
        assert (base/(name+"-OriTextures.log")).read_text().splitlines()==[texture,texture.replace("StageAfter","Region StageAfter")]
    final=later.replace("12:03","12:07").replace("4500","6060")
    assert not merge(base,"0.20.10","775",final)["confirmed_end"]
    bounded=final.split("Progress")[0]+"Bounded 6060 45678"
    samples=final.split("Progress")[0]+"Samples 4192 0 0"
    assert merge(base,"0.20.10","775",bounded+"\n"+samples)["confirmed_end"]
    for pid in ["1","0","../1"]:
        try:merge(base,"0.20.10",pid,raw)
        except ValueError:pass
        else:raise AssertionError("Only match existing runs")
print("PID, tag and time bounded. Duplicates ignored. Last progress alone never proves a clean exit.")

# Optional replay of prior captures. Never touch the source logs or the device.
if __name__=="__main__":
    import sys
    if "--archived" in sys.argv:
        from poco_progress import PROBE_TAGS
        folder=Path(__file__).resolve().parents[1]/"build/managed/device-runs"
        for v,pid in [('0.20.9','8487'),('0.20.9-fade','11302')]:
            with TemporaryDirectory() as temp:
                root=Path(temp)
                prefix='surface-'+v+'-'+pid+'-'
                raw=[]
                for tag in PROBE_TAGS:
                    f=folder/(prefix+tag+'.log')
                    if not f.exists():continue
                    lines=f.read_text(encoding="utf8").splitlines()
                    (root/f.name).write_text("\n".join(lines[:2]),encoding="utf8")
                    raw.extend(lines)
                r=merge(root,v,pid,"\n".join(raw))
                print(v,r['last_frame'],r['images'],r['confirmed_end'])
                assert not r['confirmed_end']
                assert r['last_frame']==(6054 if v=="0.20.9" else 6069)
                for f in root.glob("*.log"):
                    assert f.read_text(encoding='utf8').splitlines()==(folder/f.name).read_text(encoding='utf8').splitlines(),f.name
