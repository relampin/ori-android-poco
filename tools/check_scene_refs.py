"""Look for direct reference names in the supplied level2.zip, never stage a missing file."""
import hashlib,json,re,zipfile
from scene_bundle import manifest,OUT,GAME
from managed_inputs import SUPPLIED
from poco_live import external_requests
pack=GAME/"oriwotw_Data/level2.zip"
available=set(SUPPLIED)|{n for n,*_ in manifest()}
report={}
with zipfile.ZipFile(pack) as z:
    expected={"level2","level304","level305","sharedassets304.assets"}
    assert len(z.namelist())==4 and set(z.namelist())==expected
    for name in sorted(expected):
        original,sha=SUPPLIED[name]
        assert z.getinfo(name).file_size==(GAME/original).stat().st_size
        data=z.read(name)
        assert hashlib.sha256(data).hexdigest()==sha
        refs={n.decode("ascii") for n in re.findall(
            rb"((?:sharedassets\d+\.assets(?:\.resS)?|resources\.assets(?:\.resS)?|level\d+))\x00",data)}
        report[name]={"found_names":sorted(refs),"absent_from_inputs":sorted(refs-available)}
        print(name,len(refs),"direct names, outside the supplied set",sorted(refs-available))
log=OUT/"managed/apk-0.15.1-assets.log"
if log.is_file():
    report["unlisted_open_0151"]=external_requests(log.read_text(encoding="utf8"))
    print("Unlisted open requests during 0.15.1",report["unlisted_open_0151"])
report["scope"]="Direct name scan only. Does not establish runtime necessity or transitive completeness."
(OUT/"managed/scene-refs-155.json").write_text(json.dumps(report,indent=2))
