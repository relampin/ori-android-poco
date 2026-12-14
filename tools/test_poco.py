"""Prepare an offline test bundle, or validate that exact bundle on one POCO."""
import os
os.environ["ORI_COVERAGE"]="1"
import hashlib, json, struct, subprocess, sys, time, zipfile
from xml.etree.ElementTree import parse
from pathlib import Path
from boot import B, OUT, SRC, GAME, PAYLOADS
from build import ROOT, LOCAL
from phone_test import device
from guest_inputs import FILES
REMOTE={Path(file).name:(file,sha) for file,sha,*_ in PAYLOADS.values()}
REMOTE.update(FILES)

pkg="com.poiopro.orinative"
version=parse(SRC/"AndroidManifest.xml").getroot().attrib["{http://schemas.android.com/apk/res/android}versionName"]
apk=OUT/f"Ori-Diagnostico-{version}.apk"
report=B/f"ready-{version}.json"
def run(*args):
    subprocess.run(args,cwd=ROOT,check=True)
def script(name,*args):
    run(sys.executable,ROOT/"tools"/(name+".py"),*args)
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def arm64(data):
    if data[:6]!=b"\x7fELF\x02\x01" or struct.unpack_from("<H",data,18)[0]!=183:
        raise SystemExit("O binário não é ARM64.")
def check():
    run("java","-jar",LOCAL/"android-15/lib/apksigner.jar","verify",apk)
    with zipfile.ZipFile(apk) as z:
        libs=[n for n in z.namelist() if n.startswith("lib/")]
        if sorted(libs)!=["lib/arm64-v8a/libboot.so","lib/arm64-v8a/libdxandroid.so"] or z.testzip(): raise SystemExit("APK inválido")
        dx=z.read("lib/arm64-v8a/libdxandroid.so")
        arm64(dx)
        if dx!=(OUT/"dx-android/libdxandroid.so").read_bytes(): raise SystemExit("DXVK divergente")
        lib=z.read("lib/arm64-v8a/libboot.so")
        arm64(lib)
        if lib!=(B/"libunityboot.so").read_bytes(): raise SystemExit("Biblioteca divergente")
    arm64((B/"unity-boot").read_bytes())
    for name,(file,want) in REMOTE.items():
        if digest(GAME/file)!=want: raise SystemExit("Versão incompatível de "+file)
    result=json.loads((B/"unity-stop.json").read_text())
    trace=(B/"cpu-trace.bin").read_bytes()
    if len(trace)!=4*min(131072,result["indirect_returned"]): raise SystemExit("Registro ARM64 incompleto")
    if result["init_finished"]!=2977 or result["assembly_attached"]!=1 or result["assembly_symbols"]<203 or result["assembly_relocs"]!=700691:
        raise SystemExit("A biblioteca não chegou à fase esperada")
    if not result["runtime_started"] or result["internal_returns"]<11572:
        raise SystemExit("A inicialização do IL2CPP não chegou à fase esperada")
    if not result["metadata_views"] or result["assembly_returns"]<50876:
        raise SystemExit("O teste não chegou ao carregamento dos metadados do IL2CPP.")
    if not result["runtime_returned"] or not result["runtime_result"]:
        raise SystemExit("A inicialização do IL2CPP ainda não retornou sucesso")
    if not (1<=result["worker_runs"]<=result["worker_count"] and result["worker_switches"]>=2
            and result["assembly_returns"]>=67248):
        raise SystemExit("O teste não confirmou a execução e a volta da thread auxiliar")
    if (result["config_bytes"],result["info_bytes"])!=(163,36):
        raise SystemExit("Leitura incompleta dos dados de inicialização")
    old=13562*4
    if hashlib.sha256(trace[:old]).hexdigest()!="4bbc3d621545f9ecebe1a1ea8222e8b8d19a7154e35ff142f4af0c1bd19f9d8a":
        raise SystemExit("Divergência antes do ponto de parada 0.4.0")
    if hashlib.sha256(trace[:14503*4]).hexdigest()!="9a86e72fd3166e7b8ede3946b7e21b2c4b496fd18641cf5faaa2e5914e6796ce":
        raise SystemExit("O teste mudou antes do último ponto verificado no aparelho.")
    if hashlib.sha256(trace[:67065*4]).hexdigest()!="2296f8097a851000050afdfb2f2e7cd062518370de34c7bca7c72814ce054cbb":
        raise SystemExit("O teste mudou antes da parada da versão 0.6.0 no PC")
    if not result["locale_requests"] or result["assembly_returns"]<result["internal_returns"]:
        raise SystemExit("O teste do IL2CPP não completou as verificações regionais")
    if hashlib.sha256(trace[:68546*4]).hexdigest()!="ddbcec387528614c2a9ca87559e43314ed899b55ff24dc407b393e5c938b15a5":
        raise SystemExit("Divergência antes da parada 0.8.0")
    if hashlib.sha256(trace[:70225*4]).hexdigest()!="fc66be1c496b7d3223df391567cee58c056bffe0575d152efd9315eabf87b8d4":
        raise SystemExit("Divergência antes da parada 0.9.0")
    if not result.get("settings_bytes") or result["indirect_returned"]<83072:
        raise SystemExit("O motor ainda não leu as configurações do Unity.")
    files=[apk,B/"unity-boot",B/"unity-stop.json",B/"cpu-trace.bin",B/"offline-unity"]
    return dict(version=version,package=pkg,files={p.name:digest(p) for p in files},
                pc_result=result,device_test="pending",game_started=False)
def on_phone():
    phone,info=device()
    if info["model"]!="2311DRK48I": raise SystemExit("Modelo diferente do Poco usado no projeto.")
    print("Conferindo o código ARM64 no Poco antes de atualizar o aplicativo...",flush=True)
    script("phone_unity","--prepared")
    folder="/sdcard/Android/data/"+pkg+"/files"
    # Only inspect the diagnostic package's own directory. Never replace an
    # unexpected file, and keep the prior APK installed in that case.
    present=set()
    if phone("shell","pm","list","packages",pkg)=="package:"+pkg:
        phone("shell","mkdir","-p",folder)
        present=set(phone("shell","ls","-1a",folder).splitlines())
        for name,(file,want) in REMOTE.items():
            if name in present and phone("shell","sha256sum",folder+"/"+name).split()[0]!=want:
                raise SystemExit("Arquivo diferente encontrado no telefone. Mantido intacto: "+file)
    print("Atualizando somente o aplicativo de diagnóstico...",flush=True)
    if "Success" not in phone("install","--no-incremental","-r",apk):
        raise SystemExit("Instalação não confirmada")
    phone("shell","mkdir","-p",folder)
    for name,(file,want) in REMOTE.items():
        if name in present: continue
        remote=folder+"/"+name
        phone("push",GAME/file,remote)
        if phone("shell","sha256sum",remote).split()[0]!=want:
            raise SystemExit("Transferência incompleta de "+file)
    print("Conferindo o APK no Poco. A verificação de imagem precisa da tela desbloqueada.",flush=True)
    phone("shell","am","start","-S","-W","-n",pkg+"/.MainActivity")
    pid=phone("shell","pidof",pkg)
    for _ in range(120):
        log=phone("logcat","--pid",pid,"-d","-s","OriNative:I")
        if "ARM64 " in log and "PixelCopy 0 3/3 " in log: break
        time.sleep(.5)
    script("verify_apk")
    print("Teste conferido no Poco. O diagnóstico não inicia a campanha.")
if __name__=="__main__":
    if sys.argv[1:]==["--prepare"]:
        reference=B/"unity-stop.json"
        inputs=[SRC/"boot.c",SRC/"offline.c",*SRC.glob("*.h"),B/"launcher.o",
                B/"assembly/assembly.o",B/"unity/code.o",B/"unity/tables.o",
                ROOT/"tools/boot.py",ROOT/"tools/unity_boot.py"]
        if not reference.exists() or not (B/"offline-unity").exists() or any(
            p.stat().st_mtime_ns>reference.stat().st_mtime_ns for p in inputs):
            script("unity_boot")
        script("test_compat")
        script("phone_unity","--build-only")
        script("apk")
        report.write_text(json.dumps(check(),indent=2),encoding="utf8")
        print("Pacote preparado no PC, aguardando teste no Poco.")
    elif sys.argv[1:] in (["--check"],["--device"]):
        if check()!=json.loads(report.read_text()): raise SystemExit("Pacote alterado desde a preparação.")
        print("APK assinado e arquivos ARM64 conferidos.",flush=True)
        if sys.argv[1:]==["--device"]:
            from probe_cleanup import recover
            phone,info=device()
            if info["model"]=="2311DRK48I": recover(phone)
            on_phone()
    else:
        raise SystemExit("Use --prepare, --check ou --device")
