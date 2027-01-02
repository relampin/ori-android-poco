"""Package the ARM64 diagnostic APK using a separate local test key."""
from build import LOCAL,ROOT,OUT
from boot import B,SRC,CC
from pathlib import Path
from tempfile import TemporaryDirectory
import re, subprocess, zipfile, struct, secrets, sys
from xml.etree.ElementTree import parse

BT=LOCAL/"android-15"
JAR=LOCAL/"android-35/android.jar"
managed="--managed" in sys.argv
variants=[v for v in ("apa","pgo-train","pgo-use") if "--"+v in sys.argv]
if len(variants)>1 or (variants and not (managed and "--mobile" in sys.argv and "--profiled" in sys.argv)):
    raise SystemExit("Choose one diagnostic mode with --managed --mobile --profiled")
variant=variants[0] if variants else ""
title_window="--title-window" in sys.argv
if title_window and variant!="pgo-use":
    raise SystemExit("Title window requires --pgo-use")
source=SRC/"managed" if managed else SRC
basis=B
dx=OUT/"dx-android"
if managed:
    if B!=OUT/"coverage": raise SystemExit("Use ORI_COVERAGE=1")
    B=OUT/"managed"/("apk-"+variant if variant else "apk")
    # Only this library implements the opt-in swapchain reuse and its guards.
    # The detailed counters still require the separate presentprobe intent.
    dx=dx/("probe-present" if "--mobile" in sys.argv or "--probe-present" in sys.argv else "trial")
    if "--mobile" in sys.argv and "--profiled" in sys.argv:
        dx=OUT/"dx-android/render-lanes"
        # 0.20.54 uses the same verified optional transfer branch as the
        # .53 trial. Only ORI_RESOURCES=base selects it, never the launcher.
        if parse(source/"AndroidManifest.xml").getroot().attrib["{http://schemas.android.com/apk/res/android}versionName"] in ("0.20.56","0.20.57"):
            import hashlib
            dx=OUT/"dx-android/compact-pool"
            if hashlib.sha256((dx/"libdxandroid.so").read_bytes()).hexdigest()!="94201de2e3473b54d1fe334b258df3e48b5880e61b5c0b6b0da433652efaffa6":
                raise RuntimeError("Unexpected compact DXVK library")
        elif parse(source/"AndroidManifest.xml").getroot().attrib["{http://schemas.android.com/apk/res/android}versionName"] in ("0.20.54","0.20.55"):
            import hashlib
            dx=OUT/"dx-android/stage-updates"
            if hashlib.sha256((dx/"libdxandroid.so").read_bytes()).hexdigest()!="310102c10bcfb9b0994afd949dc1f0628eed2827e5609185956bfd95ccc343f2":
                raise RuntimeError("Unexpected staged DXVK library")
    if title_window:
        import hashlib
        dx=OUT/"dx-android/title-window"
        if hashlib.sha256((dx/"libdxandroid.so").read_bytes()).hexdigest()!="f9cd74a7440ab575edf204124e354a71f5e027e85553d924037cc011ddf0d665":
            raise RuntimeError("Unexpected title window DXVK library")
    if "--mobile" in sys.argv and b"ORI_PRESENT_REUSE" not in (dx/"libdxandroid.so").read_bytes():
        raise SystemExit("Rebuild DXVK with dx_android.py --trial --probe-present")
classes=B/"classes"
classes.mkdir(parents=True,exist_ok=True)
version=parse(source/"AndroidManifest.xml").getroot().attrib["{http://schemas.android.com/apk/res/android}versionName"]
manifest=source/"AndroidManifest.xml"
if variant:
    base_version=version
    version+="-"+variant
    xml=manifest.read_text(encoding="utf8").replace('android:versionName="'+base_version+'"','android:versionName="'+version+'"',1)
    if variant=="apa":
        xml=xml.replace("<activity ", '<profileable android:shell="true"/>\n        <activity ')
    manifest=B/"AndroidManifest.xml"
    manifest.write_text(xml,encoding="utf8")
apk=OUT/f"Ori-Diagnostico-{version}.apk"
if "--staged" in sys.argv:
    apk=B/apk.name
key=LOCAL/"ori-test.jks"
secret=LOCAL/"ori-test.secret"
def run(*cmd):
    subprocess.run(cmd,check=True)

u=basis/"unity"
unity_code=OUT/"managed/unity-opt/code.o" if managed and "--optimized" in sys.argv else u/"code.o"
if "--mobile" in sys.argv:
    from mobile_unity import mobile
    import json,hashlib
    if not managed or "--optimized" in sys.argv:raise SystemExit("Use --managed --mobile")
    unity_code=mobile/"code.o"
    with unity_code.open("rb") as stream:
        digest=hashlib.sha256()
        for data in iter(lambda:stream.read(1048576),b""):digest.update(data)
    if json.loads((mobile/"report.json").read_text())["sha256"]!=digest.hexdigest():
        raise RuntimeError("Unity mobile object does not match its build report")
if "--optimized" in sys.argv and not managed: raise SystemExit("Requires --managed")
if managed and "--mobile" in sys.argv:
    import mobile_textures
    unity_code=mobile_textures.build(rcpc=True)
extra_java=[]
extra_native=[]
assembly=basis/"assembly/assembly.o"
module=basis/"module.o"
if managed:
    from unity_boot import compile_module
    from managed_inputs import generate
    generate(B)
    import mobile_mips
    mobile_mips.generate(B)
    compile_module("module-managed.o",dual="--mobile" in sys.argv,logic="--mobile" in sys.argv,apa=variant=="apa")
    module=basis/"module-managed.o"
    assembly=OUT/"managed/assembly.o"
    if "--profiled" in sys.argv:
        if "--mobile" not in sys.argv:raise SystemExit("Use --managed --mobile --profiled")
        from mobile_assembly import dest,digest as digest_file
        assembly=dest/"assembly.o"
        if json.loads((dest/"report.json").read_text())["sha256"]!=digest_file(assembly):
            raise RuntimeError("Profiled object does not match its build report")
    extra_java=[B/"Inputs.java",source/"PadState.java",source/"GamePad.java",source/"StartupDisplay.java"]
    frames=re.findall(r"^EH_FRAME\((F_[a-f0-9]+)\)$",(SRC/"eh_probe.h").read_text(),re.M)
    if not frames or len(set(frames))!=len(frames):raise RuntimeError("Invalid catch frame list")
    # module-managed.o is compiled with AK_OFFLINE. Only its one-shot
    # Wwise posts use the offline entry in boot.c.
    extra_native=[source/"surface.c",source/"profile_store.c",source/"android_sound.c","-laaudio","-llog","-DMANAGED_EH","-Wl,--wrap=F_164712800",*["-Wl,--wrap="+f for f in frames]]
    if title_window:extra_native.append("-DORI_TITLE_WINDOW")
    import mobile_continuations
    extra_native.extend(mobile_continuations.build(B))
    if "--mobile" in sys.argv:
        if "--split-ready" in sys.argv:
            extra_native.append("-DORI_SPLIT_READY")
        if "--split-first-draw" in sys.argv or "--split-ready" in sys.argv:
            extra_native.append("-DORI_SPLIT_FIRST_DRAW")
        extra_native.extend(["-DORI_RCPC_TRIAL","-DORI_NATIVE_JOBS",source/"rcpc_trial.c",
                             source/"native_jobs.c",source/"scheduler.c","-DORI_DUAL_TRIAL",source/"dual.c",
                             "-DORI_SPLIT_TRIAL",source/"split.c",
                             "-DORI_LOGIC_TRIAL",source/"logic_trial.c"])
        if "--profiled" in sys.argv:
            extra_native.append("-DORI_RENDER_LANES")
            import mobile_wide
            control=None
            if variant=="pgo-train":
                mobile_wide.pgo_flags=["-fprofile-generate"]
                extra_native.extend(["-fprofile-generate","-DORI_PGO_TRAIN"])
            elif variant=="pgo-use":
                profile=OUT/"managed/ori-056.profdata"
                receipt=json.loads(profile.with_suffix(".profile.json").read_text())
                if (receipt["profile_sha256"]!=hashlib.sha256(profile.read_bytes()).hexdigest()
                    or receipt["fingerprint"]!=mobile_wide.EXPECTED):
                    raise ValueError("PGO profile receipt mismatch")
                extra_native.append("-DORI_PGO_USE")
                control=mobile_wide.compile_all()
                mobile_wide.pgo_flags=["-fprofile-use="+str(profile),"-Werror=profile-instr-out-of-date"]
                mobile_wide.profile_key=hashlib.sha256(profile.read_bytes()).hexdigest()
            elif variant=="apa":
                extra_native.append("-DORI_APA")
            if mobile_wide.pgo_flags:
                mobile_wide.WORK=mobile_wide.WORK.with_name("task0-"+variant)
            extra_native.extend(mobile_wide.build(control))
shaders=LOCAL/"android-ndk-r27d/shader-tools/windows-x86_64"
with (B/"monitor.h").open("w",encoding="ascii") as f:
    for stage in ("vert","frag"):
        binary=B/f"monitor.{stage}.spv"
        run(shaders/"glslc.exe","-O","--target-env=vulkan1.0",SRC/f"monitor.{stage}","-o",binary)
        run(shaders/"spirv-val.exe","--target-env","vulkan1.0",binary)
        words=[f"0x{n:x}" for n, in struct.iter_unpack("<I",binary.read_bytes())]
        f.write("static const uint32_t "+stage+"[]={"+",".join(words)+"};\n")
run(*CC, "-shared","-DLOAD_UNITY","-I",u,"-I",B,"-Wl,-z,max-page-size=16384","-Wl,--no-undefined",
    "-Wl,-Bsymbolic","-Wl,-soname,libboot.so","-Wl,--strip-all",module,basis/"launcher.o",
    u/"tables.o",unity_code,assembly,*extra_native,SRC/"host.c",SRC/"display.c","-Wl,--no-as-needed","-L",dx,"-ldxandroid","-lvulkan","-landroid","-lm","-o",B/"libunityboot.so")
if "--link-only" in sys.argv: raise SystemExit(0)
run("javac","-encoding","UTF-8","--release","8","-classpath",JAR,"-d",classes,source/"MainActivity.java",*extra_java)
run("java","-cp",BT/"lib/d8.jar","com.android.tools.r8.D8","--min-api","28","--lib",JAR,
    "--output",B,*classes.rglob("*.class"))
if not key.exists():
    if not secret.exists():
        secret.write_text(secrets.token_hex(24),encoding="ascii")
    run("keytool","-genkeypair","-keystore",key,"-storepass:file",secret,"-keypass:file",secret,
        "-alias","ori-local","-keyalg","RSA","-keysize","3072","-validity","3650","-dname","CN=Android Local Test")
signer=BT/"lib/apksigner.jar"
# Keep only the signed APK and its verification inputs, even on a failed build.
with TemporaryDirectory(dir=B, prefix="package-") as work:
    raw,aligned=Path(work)/"base.apk",Path(work)/"aligned.apk"
    run(BT/"aapt2.exe","link","-I",JAR,"--manifest",manifest,"-o",raw)
    with zipfile.ZipFile(raw,"a",zipfile.ZIP_DEFLATED,compresslevel=1 if managed else 6) as z:
        z.write(B/"classes.dex","classes.dex")
        if managed and "--mobile" in sys.argv:
            z.write(SRC/"third_party/bcdec/LICENSE","assets/licenses/bcdec.txt")
        z.write(dx/"libdxandroid.so","lib/arm64-v8a/libdxandroid.so")
        z.write(LOCAL/"dxvk-native"/"LICENSE","assets/licenses/DXVK-Native.txt")
        z.writestr("assets/licenses/Android-port.txt","Based on DXVK Native 1.9.2b, modified for Android ARM64. Android WSI, NEON, combined DXGI/D3D11 and a limited RGBA test path.")
        z.write(B/"libunityboot.so","lib/arm64-v8a/libboot.so")
    run(BT/"zipalign.exe","-f","-P","16","4",raw,aligned)
    run("java","-jar",signer,"sign","--ks",key,"--ks-pass","file:"+str(secret),"--out",apk,aligned)
run("java","-jar",signer,"verify","--verbose",apk)
print(apk)

