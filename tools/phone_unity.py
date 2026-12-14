"""Compare the experimental DLL attach stop on a POCO against the PC result."""
from boot import BOOT_STATS, B, SRC, GAME, PAYLOADS, CC, OUT
from phone_test import device
from guest_inputs import FILES
import subprocess, json, hashlib, uuid, sys

unity=B/"unity"
exe=B/"unity-boot"
if "--prepared" not in sys.argv:
    subprocess.run([*CC, "-I",unity,"-DLOAD_UNITY","-DBOOT_CLI","-Wl,-z,max-page-size=16384",
                    "-Wl,-Bsymbolic","-Wl,--strip-all", B/"module.o", B/"launcher.o",unity/"tables.o",unity/"code.o",
                    B/"assembly/assembly.o",SRC/"host.c","-Wl,--no-as-needed","-L",OUT/"dx-android","-ldxandroid","-lvulkan","-lm","-o",exe],check=True)
if "--build-only" in sys.argv:
    print("ARM64 terminal test built without ADB")
    raise SystemExit(0)

phone,info=device()
expected=json.loads((B/"unity-stop.json").read_text())
dest="/data/local/tmp/ori-"+uuid.uuid4().hex
phone("shell","mkdir",dest)
try:
    def verified_push(local,remote,digest):
        for attempt in range(2):
            try:
                phone("push",local,remote)
                if phone("shell","sha256sum",remote).split()[0]==digest: return
            except subprocess.CalledProcessError:
                if attempt: raise
        raise SystemExit("Transfer failed: "+local.name)
    verified_push(exe,dest+"/test",hashlib.sha256(exe.read_bytes()).hexdigest())
    dx=OUT/"dx-android/libdxandroid.so"
    verified_push(dx,dest+"/"+dx.name,hashlib.sha256(dx.read_bytes()).hexdigest())
    phone("shell","chmod","700",dest+"/test")
    for name in PAYLOADS:
        file,digest,*_=PAYLOADS[name]
        image=GAME/file
        if hashlib.sha256(image.read_bytes()).hexdigest()!=digest: raise SystemExit("Build mismatch")
        verified_push(image,dest+"/"+name,digest)
    for name,(file,digest) in FILES.items():
        image=GAME/file
        if hashlib.sha256(image.read_bytes()).hexdigest()!=digest: raise SystemExit("Build mismatch")
        verified_push(image,dest+"/"+name,digest)
    def execute(graphics):
        environment=["LD_LIBRARY_PATH="+dest,"DXVK_STATE_CACHE=0","DXVK_LOG_PATH=none"]
        if graphics: environment.append("ORI_GUEST_DX=1")
        try:
            return phone("shell",*environment,"timeout","45",dest+"/test",*(dest+"/"+name for name in [*PAYLOADS,*FILES]))
        except subprocess.CalledProcessError as exc:
            if exc.returncode!=1 or not exc.stdout: raise
            return exc.stdout.strip()
    output=execute(False)
    import struct
    from collections import Counter
    device_trace,_,output=output.rpartition("\n")
    trace=[int(x,16) for x in device_trace.split()]
    pc=[x for x, in struct.iter_unpack("<I",(B/"cpu-trace.bin").read_bytes())] if expected["indirect_returned"] else []
    (B/"phone-trace.bin").write_bytes(struct.pack(f"<{len(trace)}I",*trace))
    if pc!=trace:
        for label,a,b in [("Only PC",pc,trace),("Only phone",trace,pc)]:
            print(label,[(hex(0x160000000+x),n) for x,n in (Counter(a)-Counter(b)).most_common(10)])
        raise SystemExit("Different order of returned calls on POCO")
    print(output)
    parts=output.split("|")
    stats=parts[-7].split(",")
    if len(stats)!=len(BOOT_STATS): raise SystemExit("Invalid configuration counters")
    for key,value in zip(BOOT_STATS,stats):
        if int(value)!=expected[key]: raise SystemExit(f"Different {key} on phone")
        info[key]=int(value)
    fingerprint=14695981039346656037
    for target in pc:
        fingerprint=((fingerprint^target)*1099511628211)&0xffffffffffffffff
    if parts[-6]!=f"{fingerprint:016x}" or len(pc)!=min(131072,expected["indirect_returned"]):
        raise SystemExit("Inconsistent trace fingerprint or length")
    info.update(trace_fingerprint=parts[-6],trace_length=len(pc),
                trace_sha256=hashlib.sha256((B/"phone-trace.bin").read_bytes()).hexdigest())
    # A longer trace is only evidence of progress when the old prefix matches
    # and the next return is precisely the previously missing method.
    if len(trace)>13562:
        prefix=struct.pack("<13562I",*trace[:13562])
        if hashlib.sha256(prefix).hexdigest()!="4bbc3d621545f9ecebe1a1ea8222e8b8d19a7154e35ff142f4af0c1bd19f9d8a":
            raise SystemExit("Unexpected change before the 0.4.0 checkpoint")
        if trace[13562]!=0x6f35c0: raise SystemExit("Expected the missing 0.4.0 method to return")
        info.update(previous_trace_matched=True,previous_target_returns=trace.count(0x6f35c0),
                    additional_returns=int(parts[-5])-13562)
    names=["status","detail","at","extra"]
    # The last argument can be a process-specific pointer for an imported API.
    compare = 4 if expected["status"]==3 else 3
    if parts[:compare]!=[str(expected[k]) for k in names[:compare]]: raise SystemExit("Different stop on POCO")
    if "init_finished" in expected and [int(x) for x in parts[-2:]]!=[expected["init_started"],expected["init_finished"]]:
        raise SystemExit("Different initialization count on POCO")
    if "unity_entered" in expected and int(parts[-3])!=expected["unity_entered"]:
        raise SystemExit("Different UnityMain entry on POCO")
    counts=dict(zip(("indirect_returned","checkpoint_returned"),map(int,parts[-5:-3])))
    if any(expected[k]!=v for k,v in counts.items()):
        raise SystemExit("Different UnityMain call counts on POCO")
    info.update(counts)
    info.update(native_stop=dict(zip(names,parts)),test="partial UnityPlayer startup",game_started=False,
                unity_dispatch_after_dllmain=bool(int(parts[-3])),
                initializer_prefix_started=int(parts[-2]),initializer_prefix_returned=int(parts[-1]),
                binary_sha256=hashlib.sha256(exe.read_bytes()).hexdigest())
    # The CPU harness finishes at the first call requiring Android Vulkan.
    # Run the same binary a second time with the native graphics bridge enabled.
    if expected["detail"]=="CreateDXGIFactory1":
        info["cpu_checkpoint"]={key:info[key] for key in ["native_stop","trace_fingerprint","trace_length","trace_sha256"]}
        text=execute(True)
        lines=text.splitlines()
        if len(lines)<4: raise SystemExit("Missing native GPU evidence")
        final=lines[-1].split("|")
        full=[int(x,16) for x in lines[-2].split()]
        if full[:len(pc)]!=pc or len(full)!=min(131072,int(final[-5])):
            raise SystemExit("Android graphics trace diverged before the GPU checkpoint")
        fingerprint=14695981039346656037
        for target in full:
            fingerprint=((fingerprint^target)*1099511628211)&0xffffffffffffffff
        if final[-6]!=f"{fingerprint:016x}": raise SystemExit("Invalid graphics trace")
        if not any(line.startswith("DXGI factories=") for line in lines[:-2]):
            raise SystemExit("Missing DXGI status")
        if not any(line.startswith("Attempt #") and "hr=0 " in line for line in lines[:-2]):
            raise SystemExit("The renderer did not reach D3D11CreateDevice")
        blob=struct.pack(f"<{len(full)}I",*full)
        (B/"phone-gpu-trace.bin").write_bytes(blob)
        info.update(trace_length=len(full),trace_sha256=hashlib.sha256(blob).hexdigest(),
                    trace_fingerprint=final[-6],native_stop=dict(zip(names,final)),
                    indirect_returned=int(final[-5]),checkpoint_returned=int(final[-4]),
                    graphics_probe=lines[:-2])
        stats=final[-7].split(",")
        if len(stats)!=len(BOOT_STATS): raise SystemExit("Invalid GPU counter set")
        info.update(zip(BOOT_STATS,map(int,stats)))
        print("\n".join([*lines[:-2],lines[-1]]))
    (B/"unity-phone.json").write_text(json.dumps(info,indent=2),encoding="utf8")
finally:
    phone("shell","rm","-f",dest+"/libdxandroid.so",dest+"/test",dest+"/main",dest+"/unityplayer",dest+"/gameassembly",dest+"/metadata",dest+"/settings",*(dest+"/"+k for k in FILES))
    phone("shell","rmdir",dest)
