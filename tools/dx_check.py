"""Native offline D3D11 readback on the POCO. Only temporary files are deployed."""
from build import BIN,LOCAL,OUT,ROOT
from phone_test import device
import hashlib,subprocess,uuid,sys,os
build=OUT/"dx-android"
inc=LOCAL/"dxvk-native"/"include"
exe=build/"dxcheck"
lib=(build/"trial" if "--trial" in sys.argv else build)/"libdxandroid.so"
args=[BIN/"clang++.exe","--target=aarch64-linux-android28","-std=c++17","-DDXVK_NATIVE","-DNOMINMAX","-DDXVK_PLATFORM_LINUX","-Wno-ignored-attributes","-static-libstdc++"]
hdr="--hdr" in sys.argv
stream="--stream" in sys.argv
if stream:
    if not hdr:raise SystemExit("Use --trial --hdr --stream")
    args.append("-DCHECK_STREAM")
if hdr:
    if "--trial" not in sys.argv or "--rgba" in sys.argv:raise SystemExit("Use --trial --hdr")
    from dx_hdr import compile_test
    compile_test(build/"hdr_shaders.h")
    args+=["-DCHECK_HDR","-I",build]
if "--trial" in sys.argv or "--surface" in sys.argv: args.append("-DCHECK_SURFACE")
for p in (ROOT/"android/dx",inc,inc/"native",inc/"native/windows",inc/"native/directx"):
    args+=["-I",p]
subprocess.run([*args,ROOT/"android/dx_check.cpp","-L",lib.parent,"-ldxandroid","-lmediandk","-Wl,-rpath,$ORIGIN","-o",exe],check=True)
phone,info=device()
if info["model"]!="2311DRK48I": raise SystemExit("Unexpected phone")
folder="/data/local/tmp/ori-dx-"+uuid.uuid4().hex
phone("shell","mkdir",folder)
try:
    for p in (exe,lib):
        dest=folder+"/"+p.name
        phone("push",p,dest)
        if phone("shell","sha256sum",dest).split()[0]!=hashlib.sha256(p.read_bytes()).hexdigest(): raise SystemExit("Transfer failed")
    phone("shell","chmod","700",folder+"/dxcheck")
    try:
        data=phone("shell","cd",folder,"&&","DXVK_LOG_PATH=none",*(["ORI_DX_RGBA_TEST=1"] if "--rgba" in sys.argv else []),"DXVK_STATE_CACHE=0","LD_LIBRARY_PATH="+folder,"timeout","30","./dxcheck","2>&1")
    except subprocess.CalledProcessError as e:
        if stream:(lib.parent/"stream-readback.txt").write_text(str(e.stdout)+"\n"+str(e.stderr),encoding="utf8")
        print(e.stdout,e.stderr)
        raise SystemExit(e.returncode)
    print(data)
    if "D3D11 readback passed" not in data: raise SystemExit("Incomplete probe")
    if hdr and "HDR chain: 921600/921600" not in data:raise SystemExit("Missing HDR comparison")
    if stream and "Stream 0: 18/18 correct" not in data:raise SystemExit("Missing stream comparison")
    (lib.parent/("stream-readback.txt" if stream else "hdr-readback.txt" if hdr else "readback.txt")).write_text(data+"\n",encoding="utf8")
finally:
    phone("shell","rm","-f",folder+"/dxcheck",folder+"/libdxandroid.so")
    phone("shell","rmdir",folder)
