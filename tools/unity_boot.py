"""Run an experimental DLL attach in an isolated ARM64 test, independently of the APK."""
from boot import B, SRC, FLAGS, GAME, MODULES, run, NATIVE_BASE, METADATA, META_SHA, META_BASE
import hashlib, subprocess, json
from boot import SETTINGS, SETTINGS_SHA
def config_info():
    config=GAME/SETTINGS
    if hashlib.sha256(config.read_bytes()).hexdigest()!=SETTINGS_SHA:
        raise SystemExit("Unity configuration build mismatch")
    metadata=GAME/METADATA
    if hashlib.sha256(metadata.read_bytes()).hexdigest()!=META_SHA:
        raise SystemExit("Metadata does not match the expected Steam build")
    meta=metadata.stat()
    stat=config.stat()
    boot=config.with_name("boot.config")
    data=boot.read_bytes()
    if hashlib.sha256(data).hexdigest()!="067598df4ffc907c36c402637f23de7355327550e67ae2a05b2fa85c701a8a3c":
        raise SystemExit("Unexpected boot.config")
    app=config.with_name("app.info")
    info=app.read_bytes()
    if hashlib.sha256(info).hexdigest()!="781dfbfef8c6d27b13c91298938808cba9ad2b3ae9f5998826cf18e5ae8a4825":
        raise SystemExit("Unexpected app.info")
    (B/"unity"/"settings.h").write_text(
        f"#define METADATA_SIZE {meta.st_size}u\n"
        f"#define METADATA_TIME {meta.st_mtime_ns//100+116444736000000000}ull\n"
        f"#define METADATA_BASE {META_BASE:#x}ull\n"
        f"#define SETTINGS_SIZE {stat.st_size}u\n"
        f"#define SETTINGS_TIME {stat.st_mtime_ns//100+116444736000000000}ull\n"
        f"#define CONFIG_TIME {boot.stat().st_mtime_ns//100+116444736000000000}ull\n"
        f"#define APP_TIME {app.stat().st_mtime_ns//100+116444736000000000}ull\n"
        "static const unsigned char app_info[]={"+",".join(map(str,info))+"};\n"
        "static const unsigned char boot_config[]={"+",".join(map(str,data))+"};\n",encoding="ascii")

def compile_module(output_name="module.o",*,dual=False,logic=False,apa=False):
    import dx_methods
    unity=B/"unity"
    config_info()
    import guest_inputs
    guest_inputs.generate(unity)
    import locale_data
    locale_data.generate(unity)
    for name in ("main","unityplayer","gameassembly"):
        file,hash_expected,*_=MODULES[name]
        if hashlib.sha256((GAME/file).read_bytes()).hexdigest()!=hash_expected:
            raise SystemExit("Build mismatch")
    scene_flags=["-DPOCO_SCENE"] if output_name in {"module-hot.o","module-managed.o"} else []
    if output_name=="module-managed.o":
        import ak_bridge
        ak_bridge.generate(unity)
        scene_flags.append("-DAK_OFFLINE")
        if apa:scene_flags.append("-DORI_APA")
        if dual:scene_flags.extend(["-DORI_DUAL_TRIAL","-DORI_SPLIT_TRIAL"])
        if logic:scene_flags.append("-DORI_LOGIC_TRIAL")
    subprocess.run([*FLAGS,*scene_flags,"-DLOAD_UNITY","-I",dx_methods.dest,"-I",unity,"-c",SRC/"boot.c","-o",B/output_name],check=True)

def test():
    compile_module()
    unity=B/"unity"
    builtins=subprocess.check_output([*FLAGS[:2],"-print-libgcc-file-name"],text=True).strip()
    subprocess.run([*FLAGS,"-static","-nostdlib","-Wl,-e,boot_start",f"-Wl,--image-base={NATIVE_BASE:#x}",B/"module.o",B/"launcher.o",
                    unity/"code.o",unity/"tables.o",B/"assembly/assembly.o",SRC/"offline.c",builtins,"-o",B/"offline-unity"],check=True)
    result=run((GAME/MODULES["main"][0]).read_bytes(),None,GAME/MODULES["unityplayer"][0])
    temp=B/"unity-stop.json.partial"
    temp.write_text(json.dumps(result,indent=2),encoding="utf8")
    temp.replace(B/"unity-stop.json")
if __name__=="__main__":
    test()
