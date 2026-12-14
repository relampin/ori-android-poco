"""Offline tests for the installer. No phone or adb process is used."""
from unittest.mock import patch
from pathlib import Path
import test_poco as runner

def scenario(problem=None):
    calls=[]
    files={k:sha for k,(_,sha) in runner.REMOTE.items()}
    existing=dict(files)
    del existing["GameAssembly.dll"],existing["global-metadata.dat"],existing["globalgamemanagers"]
    if problem=="wrong engine": existing["unity-default.bin"]="invalid"
    if problem=="no engine":
        for key in runner.FILES: del existing[key]
    if problem=="wrong settings": existing["globalgamemanagers"]="invalid"
    if problem=="wrong metadata": existing["global-metadata.dat"]="invalid"
    if problem=="all present": existing=dict(files)
    if problem=="unexpected file": existing["GameAssembly.dll"]="invalid"
    def fake_device(*args):
        calls.append(args)
        if args[:2]==("shell","pm"): return "package:"+runner.pkg
        if args[0]=="install": return "Success"
        if args[0]=="push":
            local=Path(args[2]).name
            assert args[1]==runner.GAME/runner.REMOTE[local][0]
            assert args[2].endswith("/"+local) and local in ("GameAssembly.dll","global-metadata.dat","globalgamemanagers",*runner.FILES) and local not in existing
            existing[local]=files[local]
        if args[:2]==("shell","ls"): return "\n".join(existing)
        if args[:2]==("shell","sha256sum"): return existing[Path(args[2]).name]+" filename"
        if args[:2]==("shell","pidof"): return "11"
        if args[0]=="logcat": return "ARM64 result\nPixelCopy 0 3/3 "
        return ""
    def stub(name,*args):
        calls.append((name,*args))
        if name=="phone_unity" and problem=="different trace": raise SystemExit("Different trace")
    model="other" if problem=="other phone" else "2311DRK48I"
    with patch.object(runner,"device",return_value=(fake_device,{"model":model})),patch.object(runner,"script",stub):
        try:
            with patch("builtins.print"): runner.on_phone()
        except SystemExit:
            assert problem
        else:
            assert problem in (None,"all present","no engine")
    steps=[step[0] for step in calls]
    if problem=="other phone": assert not steps
    elif problem=="different trace": assert steps==["phone_unity"]
    elif problem in ("unexpected file","wrong metadata","wrong settings","wrong engine"): assert "install" not in steps and "push" not in steps and "verify_apk" not in steps
    elif problem=="all present":
        assert "push" not in steps and steps[-1]=="verify_apk"
    else:
        assert steps[0]=="phone_unity" and steps.index("install")<steps.index("push")
        assert steps.count("push")==3+(len(runner.FILES) if problem=="no engine" else 0) and steps[-1]=="verify_apk"
for case in ["other phone","different trace","unexpected file","wrong metadata","wrong settings","wrong engine","no engine","all present",None]:
    scenario(case)
print("Offline installer simulation passed. No ADB command was executed.")


# The CLI and APK read the same CSV that the native Android host emits.
import re
from boot import BOOT_STATS
source=(runner.SRC/"host.c").read_text(encoding="utf8")
args=source.split("static void record_unity(void)",1)[1].split("snprintf(",1)[1]
fmt=args.split("settings_queries,",1)[0].split("|")[1]
columns=args[args.index("settings_queries,"):args.index("fingerprint,indirect_returned")].strip().strip(",")
assert tuple(v.strip() for v in columns.split(","))==BOOT_STATS
assert fmt.count("%")==len(BOOT_STATS) and fmt.count("PRIu64")==1
java=(runner.SRC/"MainActivity.java").read_text(encoding="utf8")
assert "config.length!="+str(len(BOOT_STATS)) in java
assert "int assemblyFd, int metadataFd" in java
assert all(digest in java for _,digest,*_ in runner.PAYLOADS.values())
assert BOOT_STATS[15]=="metadata_views" and BOOT_STATS[12]=="assembly_returns"
assert max(int(v) for v in re.findall(r"config\[(\d+)\]",java))<len(BOOT_STATS)
print("CLI and APK counters, Java hashes and descriptor checks passed.")

# Extend the saved 0.7.0 pair with synthetic thread counters for offline parsing tests.
# Check that missing or divergent frames never pass the graphics test.
import runpy, tempfile, json, hashlib
import boot, phone_test
from contextlib import redirect_stdout
from io import StringIO
def replay():
    old=runner.OUT/"boot/verified-070"
    fixture=old/"apk-0.7.0-test.json"
    if not fixture.is_file(): return
    device_result=json.loads(fixture.read_text(encoding="utf8"))
    fields=device_result["status"].split("|")
    fields[-7]+=",1,1,2,0"
    expected=json.loads((old/"unity-phone.json").read_text(encoding="utf8"))
    expected.update(worker_count=1,worker_runs=1,worker_switches=2,settings_bytes=0)
    with tempfile.TemporaryDirectory() as name:
        work=Path(name)
        (work/"unity-phone.json").write_text(json.dumps(expected))
        apk=work/runner.apk.name
        apk.write_bytes(b"offline-test-fixture")
        def fake(*args):
            if args[:2]==("shell","pidof"): return "707"
            if args[:2]==("shell","pm"): return "package:/fixture/base.apk"
            if args[:2]==("shell","sha256sum"): return hashlib.sha256(apk.read_bytes()).hexdigest()
            if args[0]=="logcat": return log
            raise AssertionError(args)
        with patch.object(boot,"B",work),patch.object(boot,"OUT",work),patch.object(phone_test,"device",return_value=(fake,{})):
            for case in ("locked","mismatch","full"):
                log="ARM64 "+"|".join(fields)+"\n"
                if case!="locked": log+="D3D11 Vulkan OK test\nPixelCopy 0 3/3 colors\n"
                if case=="mismatch": log=log.replace(",1,1,2,0|",",1,1,3,0|")
                try:
                    with redirect_stdout(StringIO()): runpy.run_path(str(runner.ROOT/"tools/verify_apk.py"))
                except SystemExit as e:
                    if case=="locked":
                        assert "Vulkan" in str(e)
                        info=json.loads((work/f"apk-{runner.version}-native.json").read_text())
                        assert info["native_verified"] and not info["graphics_verified"]
                    else: assert case=="mismatch" and "worker_switches" in str(e)
                else: assert case=="full"
                assert (work/f"apk-{runner.version}-test.json").exists()==(case=="full")
    print("Simulated APK verification passed: locked screen, mismatched counters, verified frame.")
replay()
