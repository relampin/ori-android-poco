"""Temporary CLI-only development run on the previously verified phone."""
from boot import B, PAYLOADS, SRC, CC
from phone_test import device
from unity_boot import compile_module
from pathlib import Path
import hashlib, subprocess, uuid

def probe(recompile=True):
    phone,info=device()
    if info["model"]!="2311DRK48I": raise SystemExit("Unexpected model")
    u=B/"unity"
    exe=B/"probe-arm64"
    if recompile: compile_module()
    subprocess.run([*CC,"-I",u,"-DLOAD_UNITY","-DBOOT_CLI","-Wl,-z,max-page-size=16384",
                    "-Wl,-Bsymbolic",B/"module.o",B/"launcher.o",u/"tables.o",u/"code.o",
                    B/"assembly/assembly.o",SRC/"host.c","-lvulkan","-lm","-o",exe],check=True)
    paths=[]
    for file,digest,*_ in PAYLOADS.values():
        remote="/sdcard/Android/data/com.poiopro.orinative/files/"+Path(file).name
        if phone("shell","sha256sum",remote).split()[0]!=digest: raise SystemExit("Input mismatch")
        paths.append(remote)
    temp="/data/local/tmp/ori-probe-"+uuid.uuid4().hex
    try:
        expected=hashlib.sha256(exe.read_bytes()).hexdigest()
        for attempt in range(2):
            try:
                phone("push",exe,temp)
                if phone("shell","sha256sum",temp).split()[0]==expected: break
            except subprocess.CalledProcessError as error:
                if attempt: raise
                print("Temporary transfer failed",error.stderr)
        else: raise SystemExit("Transfer mismatch")
        phone("shell","chmod","700",temp)
        try:
            data=phone("shell","timeout","30",temp,*paths)
        except subprocess.CalledProcessError as e:
            if e.returncode!=1 or not e.stdout:
                print((e.stderr or "")[-350:],(e.stdout or "")[-350:])
                raise
            data=e.stdout.strip()
        result=data.splitlines()[-1]
        print(result)
        return result
    finally:
        phone("shell","rm","-f",temp)

if __name__=="__main__": probe()
