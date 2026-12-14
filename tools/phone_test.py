"""Test on a single authorized POCO X6 Pro. Never access actual saves."""
from pathlib import Path
import hashlib, json, subprocess, uuid
from boot import B,GAME, MODULES
from build import LOCAL

ADB=LOCAL/"platform-tools/adb.exe"

def adb(*args):
    # Device disconnection must not block the USB log reader indefinitely.
    timeout=12 if "logcat" in args else None
    return subprocess.run([ADB,*args],check=True,capture_output=True,text=True,encoding="utf8",errors="replace",timeout=timeout).stdout.strip()

def device():
    found=[line.split()[0] for line in adb("devices").splitlines() if line.endswith("\tdevice")]
    if len(found)!=1:
        raise SystemExit("Connect only the authorized POCO X6 Pro")
    serial=found[0]
    def phone(*args):
        return adb("-s",serial,*args)
    def prop(name): return phone("shell","getprop",name)
    info={key:prop("ro.product."+key) for key in ("brand","model","device","cpu.abi")}
    if (info["brand"].upper(),info["device"],info["cpu.abi"])!=("POCO","duchamp","arm64-v8a"):
        raise SystemExit("Unexpected phone")
    info["api"]=prop("ro.build.version.sdk")
    return phone,info


if __name__=="__main__":
    phone,info=device()
    file,digest,*_=MODULES["main"]
    image=GAME/file
    if hashlib.sha256(image.read_bytes()).hexdigest()!=digest: raise SystemExit("Build mismatch")
    dest="/data/local/tmp/ori-"+uuid.uuid4().hex
    phone("shell","mkdir",dest)
    try:
        phone("push",B/"arm64-boot",dest+"/test")
        phone("shell","chmod","700",dest+"/test")
        phone("push",image,dest+"/input")
        if phone("shell","sha256sum",dest+"/input").split()[0]!=digest: raise SystemExit("Transfer failed")
        line=phone("shell",dest+"/test",dest+"/input")
        print(info,line)
        parts=line.split("|")
        if parts[:4]!=["1","UnityMain","0x140001000","0x140000000"]: raise SystemExit("Unexpected result")
        info.update(steam_build=5845748,launcher_sha256=digest,unity_import=True,unity_engine_started=False,
                    native_result=line,boot_sha256=hashlib.sha256((B/"arm64-boot").read_bytes()).hexdigest())
        (B/"phone.json").write_text(json.dumps(info,indent=2),encoding="utf8")
    finally:
        phone("shell","rm","-f",dest+"/input",dest+"/test")
        phone("shell","rmdir",dest)
