"""Keep immutable ARM64 modules on the test phone during API development."""
from pathlib import Path
import time, subprocess, shutil, hashlib, sys, uuid, json
import boot
from boot import OUT, CC, PAYLOADS, SRC, GAME
from phone_test import device
B=boot.B=OUT/("boot" if "--reference" in sys.argv else "coverage")
from unity_boot import compile_module, SETTINGS, SETTINGS_SHA

def digest(p):
    with p.open("rb") as f:
        h=hashlib.sha256()
        for buf in iter(lambda:f.read(1048576),b""): h.update(buf)
        return h.hexdigest()

def main():
    u=B/"unity"
    if B!=OUT/"boot":
        shutil.copy2(OUT/"boot/unity/assembly.h",u/"assembly.h")
    managed="--managed" in sys.argv
    root=OUT/"managed" if managed else B
    assembly=root/"assembly.o" if managed else B/"assembly/assembly.o"
    lib=root/"libunits.so"
    exe=B/"probe-hot"
    flags=[*CC,"-I",u,"-DLOAD_UNITY","-DBOOT_CLI","-DFAST_PROBE","-Wl,-z,max-page-size=16384","-Wl,--strip-all"]
    objects=[u/"code.o",u/"tables.o",assembly,B/"launcher.o"]
    if not lib.exists() or lib.stat().st_mtime_ns<max(f.stat().st_mtime_ns for f in objects):
        tmp=lib.with_suffix(".new.so")
        subprocess.run([*flags,"-shared","-Wl,-soname,libunits.so",*objects,"-lm","-o",tmp],check=True)
        tmp.replace(lib)
    phone,info=device()
    if info["model"]!="2311DRK48I": raise SystemExit("Unexpected phone")
    paths=[]
    scene=[]
    if "--scene" in sys.argv:
        from managed_inputs import supplied_paths
        scene=supplied_paths(phone)
        print("Verified on device",scene,flush=True)
    for file,sha,*_ in PAYLOADS.values():
        if file==SETTINGS: continue
        p="/sdcard/Android/data/com.poiopro.orinative/files/"+Path(file).name
        if phone("shell","sha256sum",p).split()[0]!=sha: raise SystemExit("Input mismatch")
        paths.append(p)
    if digest(GAME/SETTINGS)!=SETTINGS_SHA: raise SystemExit("Settings mismatch")
    from probe_cleanup import record, recover
    recover(phone)
    temp="/data/local/tmp/ori-live-"+uuid.uuid4().hex
    files=[]
    def push(src):
        p=temp+"/"+src.name
        if p not in files: files.append(p)
        phone("push",src,p)
        sha=digest(src)
        if phone("shell","sha256sum",p).split()[0]!=sha: raise RuntimeError("Checksum mismatch")
        return p
    signal=B/"live-command.txt"
    if signal.exists(): raise RuntimeError("Stale command")
    phone("shell","mkdir",temp)
    record.write_text(temp,encoding="ascii")
    try:
        print("Sending module",lib.stat().st_size,flush=True)
        push(lib)
        libhash=digest(lib)
        print("Module ready on phone",libhash,flush=True)
        dx=(OUT/"dx-android/trial" if "--trial" in sys.argv else OUT/"dx-android")/"libdxandroid.so"
        push(dx)
        stamp=dx.stat().st_mtime_ns
        paths.append(push(GAME/SETTINGS))
        from guest_inputs import FILES
        for name,(rel,sha) in FILES.items():
            if digest(GAME/rel)!=sha: raise ValueError(rel)
            remote=temp+"/"+name
            phone("push",GAME/rel,remote)
            if phone("shell","sha256sum",remote).split()[0]!=sha: raise RuntimeError("Engine library changed")
            paths.append(remote)
        for attempt in range(120):
            try:
                if stamp!=dx.stat().st_mtime_ns:
                    push(dx)
                    stamp=dx.stat().st_mtime_ns
                compile_module("module-hot.o")
                subprocess.run([*flags,"-Wl,-E","-Wl,--allow-shlib-undefined",B/"module-hot.o",SRC/"host.c",
                            "-L",root,"-lunits","-Wl,--no-as-needed","-L",dx.parent,"-lmediandk","-ldl","-ldxandroid","-lvulkan","-lm","-o",exe],check=True)
                remote=push(exe)
                phone("shell","chmod","700",remote)
                try:
                    result=phone("shell","DXVK_STATE_CACHE=0","DXVK_LOG_PATH=none","LD_LIBRARY_PATH="+temp,"timeout","155" if scene else "65",remote,*paths,*scene,"2>&1")
                except subprocess.CalledProcessError as e:
                    result=(e.stdout or "")+(e.stderr or "")
                    if e.returncode!=1: print("Process status",e.returncode)
                print(result[-1800:],flush=True)
                (B/"last-graphics.log").write_text(result,encoding="utf8")
                if managed:
                    (root/("test-"+str(time.time_ns())+".log")).write_text(result,encoding="utf8")
                if "|" in result and result.strip().splitlines()[-1].count("|")>=10:
                    data=dict(device=info,result=result.strip(),module_sha256=libhash,loader_sha256=digest(exe))
                    (B/"live-result.json").write_text(json.dumps(data,indent=2))
            except subprocess.CalledProcessError as e:
                print("Build or transfer failure",e.stderr)
                if "--once" in sys.argv: raise
            if "--once" in sys.argv: break
            print("Waiting for test or stop",flush=True)
            deadline=time.monotonic()+900
            while not signal.exists() and time.monotonic()<deadline: time.sleep(.35)
            if not signal.exists(): break
            action=signal.read_text(encoding="utf-8-sig").strip()
            signal.unlink()
            if action=="stop": break
            if action=="refresh" and scene:
                import importlib,managed_inputs
                scene=importlib.reload(managed_inputs).supplied_paths(phone)
                print("Updated inputs",scene,flush=True)
            elif action!="test": raise SystemExit("Invalid signal")
    finally:
        try: recover(phone)
        except subprocess.CalledProcessError: print("Cleanup pending after USB disconnect")
if __name__=="__main__": main()
