"""Confirm the installed diagnostic matches the local signed package and test."""
import hashlib
import json
from boot import BOOT_STATS, B, OUT, SRC
from xml.etree.ElementTree import parse
from phone_test import device

phone,info=device()
pkg="com.poiopro.orinative"
pid=phone("shell","pidof",pkg)
if not pid.isdigit(): raise SystemExit("Diagnostic is not running")
log=phone("logcat","--pid",pid,"-d","-s","OriNative:I")
if "ARM64 " not in log: raise SystemExit("No native result for current PID")
version=parse(SRC/"AndroidManifest.xml").getroot().attrib["{http://schemas.android.com/apk/res/android}versionName"]
apk=OUT/f"Ori-Diagnostico-{version}.apk"
digest=hashlib.sha256(apk.read_bytes()).hexdigest()
path=phone("shell","pm","path",pkg).removeprefix("package:")
if phone("shell","sha256sum",path).split()[0]!=digest: raise SystemExit("Installed APK differs")
result=log.rsplit("ARM64 ",1)[-1].splitlines()[0].strip()
frame_verified="D3D11 Vulkan OK " in log and "PixelCopy 0 3/3 " in log
parts=result.split("|")
expected=json.loads((B/"unity-phone.json").read_text())
keys=["status","detail","at","extra"]
if expected["native_stop"]["status"]!="3" and expected["native_stop"]["detail"]!="D3D11CreateDevice HRESULT": keys.pop()  # Process-specific argument pointer
if parts[:len(keys)]!=[expected["native_stop"][name] for name in keys]:
    raise SystemExit("App differs from device CLI")
counts=dict(zip(("indirect_returned","checkpoint_returned"),map(int,parts[-5:-3])))
if any(expected[k]!=v for k,v in counts.items()):
    raise SystemExit("Different UnityMain call counts in APK")
info.update(counts)
stats=parts[-7].split(",")
if len(stats)!=len(BOOT_STATS): raise SystemExit("Invalid configuration counters")
for key,value in zip(BOOT_STATS,stats):
    if int(value)!=expected[key]: raise SystemExit(f"Different {key} in APK")
    info[key]=int(value)
if parts[-6]!=expected["trace_fingerprint"]: raise SystemExit("APK trace differs from CLI")
if "graphics_probe" in expected:
    gpu=[l for l in expected["graphics_probe"] if l.startswith("GPU ")]
    if len(gpu)!=1 or not any(line.rstrip().endswith(gpu[0]) for line in log.splitlines()):
        raise SystemExit("APK and CLI graphics counters differ")
    info["graphics_probe"]=expected["graphics_probe"]
info.update(trace_fingerprint=parts[-6],trace_length=expected["trace_length"])
if parts[-3:]!=["1","2977","2977"]: raise SystemExit("Unexpected initialization")
info.update(package=pkg,version=version,apk_sha256=digest,status=result,
            native_verified=True,graphics_verified=frame_verified,game_started=False)
if not frame_verified:
    info.update(verified_frames=0)
    (B/f"apk-{version}-native.json").write_text(json.dumps(info,indent=2),encoding="utf8")
    raise SystemExit("APK e execução ARM64 conferidos. Falta validar a imagem Vulkan com a tela desbloqueada.")
info.update(verified_frames=log.count("PixelCopy 0 3/3 "),
            test_surface=log.rsplit("D3D11 Vulkan OK ",1)[1].splitlines()[0],
            pixel_copy=log.rsplit("PixelCopy ",1)[1].splitlines()[0],
            rendered_content="D3D11 to Vulkan RGBA diagnostic only",
            dllmain_succeeded=True,unity_main_entered=True,game_started=False)
(B/f"apk-{version}-test.json").write_text(json.dumps(info,indent=2),encoding="utf8")
print(info)
