"""Verify the local ARM64 player and measure frames on the authorized Poco."""
from build import OUT,LOCAL
from phone_test import device
from test_poco import REMOTE,pkg
import sys,json,re,hashlib,zipfile,time,subprocess
from pathlib import Path
from xml.etree.ElementTree import parse

def sha(f):
    h=hashlib.sha256()
    for chunk in iter(lambda:f.read(1048576),b""):h.update(chunk)
    return h.hexdigest()
def digest(path):
    with path.open("rb") as f:return sha(f)

def main():
    version=parse(Path(__file__).resolve().parents[1]/"android/managed/AndroidManifest.xml").getroot().attrib["{http://schemas.android.com/apk/res/android}versionName"]
    release=tuple(map(int,version.split(".")))
    variant=""
    title_window="--title-window" in sys.argv
    if title_window:sys.argv.remove("--title-window")
    if "--variant" in sys.argv:
        i=sys.argv.index("--variant")
        variant=sys.argv[i+1]
        del sys.argv[i:i+2]
        if variant not in ("apa","pgo-train","pgo-use") or sys.argv[1:] not in (["--check"],["--install-only"]):
            raise SystemExit("Use --variant apa|pgo-train|pgo-use with --check or --install-only")
        version+="-"+variant
    built=OUT/"managed"/("apk-"+variant if variant else "apk")
    apk=OUT/f"Ori-Diagnostico-{version}.apk"
    subprocess.run(["java","-jar",LOCAL/"android-15/lib/apksigner.jar","verify",apk],check=True)
    dx="probe-present" if release>=(0,20,37) else "trial"
    if "--probe-present" in sys.argv:
        dx="probe-present"
        sys.argv.remove("--probe-present")
    if release>=(0,20,49):dx="render-lanes"
    if release in ((0,20,54),(0,20,55)):
        dx="stage-updates"
        if digest(OUT/"dx-android"/dx/"libdxandroid.so")!="310102c10bcfb9b0994afd949dc1f0628eed2827e5609185956bfd95ccc343f2":
            raise SystemExit("DXVK diferente do usado no percurso da 0.20.53.")
    if release in ((0,20,56),(0,20,57)):
        dx="compact-pool"
        if digest(OUT/"dx-android"/dx/"libdxandroid.so")!="94201de2e3473b54d1fe334b258df3e48b5880e61b5c0b6b0da433652efaffa6":
            raise SystemExit("DXVK compact pool mismatch")
    if title_window:
        if version!="0.20.57-pgo-use":
            raise SystemExit("Unexpected title-window variant")
        dx="title-window"
        if digest(OUT/"dx-android"/dx/"libdxandroid.so")!="f9cd74a7440ab575edf204124e354a71f5e027e85553d924037cc011ddf0d665":
            raise SystemExit("DXVK title window mismatch")
    expected={"lib/arm64-v8a/libboot.so":built/"libunityboot.so",
              "lib/arm64-v8a/libdxandroid.so":OUT/"dx-android"/dx/"libdxandroid.so"}
    with zipfile.ZipFile(apk) as z:
        if release>=(0,20,37) and b"ORI_PRESENT_REUSE" not in z.read("lib/arm64-v8a/libdxandroid.so"):
            raise SystemExit("A biblioteca DXVK não inclui o controle de reutilização.")
        with z.open("classes.dex") as code:
            if sha(code)!=digest(built/"classes.dex"):
                raise SystemExit("Código Android diferente da compilação atual.")
        if release >= (0,16,0):
            from managed_inputs import check_compiled_inputs
            try:check_compiled_inputs(built)
            except RuntimeError as error:raise SystemExit(str(error))
        if release >= (0,15,5):
            if z.read("assets/licenses/bcdec.txt")!=(Path(__file__).resolve().parents[1]/"android/third_party/bcdec/LICENSE").read_bytes():
                raise SystemExit("Licença do decodificador ausente ou incorreta.")
            info=subprocess.check_output([LOCAL/"android-15/aapt2.exe","dump","badging",apk],text=True,encoding="utf8",errors="replace")
            if ("package: name='"+pkg+"'" not in info or "versionName='"+version+"'" not in info
                or "native-code: 'arm64-v8a'" not in info):
                raise SystemExit("Pacote, versão ou ABI no manifesto incorretos.")
        if {n for n in z.namelist() if n.startswith("lib/")}!=set(expected): raise SystemExit("Bibliotecas inesperadas.")
        if any((Path(n).name=="shared307.bin" or n.endswith((".assets",".resS",".resource",".pcm",".wav",".ogg",".bnk",".wem",".dll",".exe")) or re.fullmatch(r"level\d+",Path(n).name)) for n in z.namelist()):raise SystemExit("Conteúdo indevido no APK.")
        # The normal launcher should also verify a locally built probe APK.
        # Explicit --probe-present still requires that exact library.
        if dx=="trial" and release>=(0,20,32):
            probe=OUT/"dx-android/probe-present/libdxandroid.so"
            lib="lib/arm64-v8a/libdxandroid.so"
            if probe.is_file():
                with z.open(lib) as f:
                    if sha(f)==digest(probe):expected[lib]=probe
        for name,p in expected.items():
            with p.open("rb") as f: header=f.read(20)
            if header[:6]!=bytes.fromhex("7f454c460201") or header[18:20]!=bytes.fromhex("b700"):
                raise SystemExit("Arquitetura inesperada.")
            with z.open(name) as f:
                if sha(f)!=digest(p):raise SystemExit("Arquivo ARM64 diferente.")
    want=digest(apk)
    print("APK ARM64 assinado e verificado",want,flush=True)
    if sys.argv[1:]==["--check"]:return
    if sys.argv[1:] not in (["--device"],["--device","--inspect-passes"],["--install-only"]):raise SystemExit("Use --check, --install-only ou --device [--inspect-passes].")
    phone,report=device()
    if report["model"]!="2311DRK48I":raise SystemExit("Modelo diferente do Poco X6 Pro.")
    folder=f"/sdcard/Android/data/{pkg}/files/"
    from poco_progress import collect
    previous=None
    try:previous=collect(phone,folder)
    except (subprocess.SubprocessError,OSError) as e:
        print("Não foi possível recuperar os registros anteriores.",type(e).__name__)
    for name,(_,h) in REMOTE.items():
        if phone("shell","sha256sum",folder+name).split()[0]!=h:raise SystemExit("Arquivo divergente no Poco: "+name)
    from managed_inputs import supplied_paths
    scene_paths=supplied_paths(phone)
    preview=None
    if release >= (0,16,1):
        from effect_inputs import stage_preview,registered
        if registered():
            try:preview=stage_preview(phone,folder)
            except (OSError,RuntimeError,subprocess.SubprocessError) as error:
                print("Teste dos efeitos indisponível. A saída usará o clique se necessário.",error)
    def installed():
        path=phone("shell","pm","path",pkg).removeprefix("package:")
        return path.startswith("/") and phone("shell","sha256sum",path).split()[0]==want
    if not installed():
        print("Atualizando o diagnóstico local no Poco…",flush=True)
        if "Success" not in phone("install","--no-incremental","-r",apk) or not installed():
            raise SystemExit("Instalação não confirmada.")
    receipt=dict(report,package=pkg,version=version,apk_sha256=want,
        scene_inputs=[Path(p).name for p in scene_paths if p!="-"],effect_preview=preview,installed_verified=True)
    if release in ((0,20,56),(0,20,57)):
        receipt.update(pool_trial_mib=8,dx_sha256=digest(expected["lib/arm64-v8a/libdxandroid.so"]))
    (OUT/"managed"/f"apk-{version}-install.json").write_text(json.dumps(receipt,indent=2),encoding="utf8")
    print("Instalação verificada no Poco.",flush=True)
    if sys.argv[1:]==["--install-only"]:return
    def locked():
        return "showing=true" in phone("shell","dumpsys window policy | grep showing= | head -1")
    if locked():
        print("Tela bloqueada. Verificando o APK numa superfície fora da tela.",flush=True)
        cli=Path(__file__).with_name("test_surface.py")
        raise SystemExit(subprocess.run([sys.executable,cli,*sys.argv[2:]]).returncode)
    print("Abrindo o Unity no Poco…",flush=True)
    phone("shell","am","start","-S","-W","-n",pkg+"/.MainActivity","--ez","autocheck","true","--ez","inspectpasses",str("--inspect-passes" in sys.argv).lower())
    pid=phone("shell","pidof",pkg)
    if not pid.isdigit():raise SystemExit("Processo indisponível.")
    (OUT/"managed/last-usb-run.txt").write_text(version+" "+pid,encoding="ascii")
    from poco_live import Progress,external_requests,frame_comparison
    from poco_progress import preserve_log
    capture=OUT/"managed/device-runs"
    capture.mkdir(parents=True,exist_ok=True)
    def retain(tag,text):
        path=capture/f"apk-{version}-{pid}-{tag}.log"
        preserve_log(path,[l for l in text.splitlines() if " "+tag+":" in l or " "+tag+" " in l])
        return path.read_text(encoding="utf8") if path.is_file() else text
    next_snapshot=0
    monitor=Progress(previous)
    deadline=time.monotonic()+1800
    log=""
    while time.monotonic()<deadline:
        try:
            log=phone("logcat","--pid",pid,"-d","-s","OriNative:I")
            if time.monotonic()>=next_snapshot:
                retain("OriNative",log)
                frame_log=phone("logcat","--pid",pid,"-d","-s","OriTextures:I","OriAssets:I","OriUnwind:I")
                retain("OriTextures",frame_log)
                retain("OriAssets",frame_log)
                retain("OriUnwind",frame_log)
                next_snapshot=time.monotonic()+20
        except subprocess.SubprocessError:
            raise SystemExit("Leitura USB interrompida. O histórico local será consultado ao reconectar.")
        starting=monitor.start is None
        for status in monitor.update(log):print(status,flush=True)
        if starting and monitor.start is not None:
            report["profile_start"]=monitor.start
            (OUT/"managed"/f"apk-{version}-{pid}-profile.json").write_text(
                json.dumps(monitor.start,indent=2),encoding="utf8")
        if log:(OUT/"managed"/f"apk-{version}-progress.log").write_text(log,encoding="utf8")
        if "Input failure" in log or ("ARM64 " in log and "Frames [" in log):
            break
        if not phone("shell","if [ -d /proc/"+pid+" ]; then echo running; fi"):break
        time.sleep(1)
    diagnostic=phone("logcat","--pid",pid,"-d","-s","OriTextures:I","OriShaders:I","OriProfile:I","OriAudio:I","OriUnwind:I")
    (OUT/"managed"/f"apk-{version}-resources.log").write_text(diagnostic,encoding="utf8")
    (OUT/"managed"/f"apk-{version}-unwind.log").write_text(retain("OriUnwind",diagnostic),encoding="utf8")
    assets=retain("OriAssets",phone("logcat","--pid",pid,"-d","-s","OriAssets:I"))
    (OUT/"managed"/f"apk-{version}-assets.log").write_text(assets,encoding="utf8")
    comparison=frame_comparison(retain("OriTextures",diagnostic),retain("OriNative",log))
    report["frame_comparison"]=comparison
    (OUT/"managed"/f"apk-{version}-frames.json").write_text(json.dumps(comparison,indent=2),encoding="ascii")
    unknown=external_requests(assets)
    probes=external_requests(assets,op="stat")
    report["external_open_requests"]=unknown
    report["external_stat_only"]=[name for name in probes if name.lower() not in {n.lower() for n in unknown}]
    if unknown:
        print("Arquivos que o Unity tentou abrir fora da lista atual",", ".join(unknown),flush=True)
        (OUT/"managed"/f"apk-{version}-requests.json").write_text(json.dumps(unknown,indent=2),encoding="ascii")
    (OUT/"managed/app.log").write_text(log,encoding="utf8")
    print(log[-1200:])
    if "ARM64 " not in log or "Frames [" not in log:
        if time.monotonic()>=deadline and phone("shell","if [ -d /proc/"+pid+" ]; then echo running; fi"):
            collect(phone,folder)
            print("Coleta de 30 minutos encerrada. O aplicativo continua aberto. Jogabilidade pendente de confirmação.")
            return
        records=phone("shell","dumpsys","activity","exit-info",pkg).split("ApplicationExitInfo #")
        record=next((r for r in records if " pid="+pid+" " in r),None)
        if record:
            (OUT/"managed"/f"apk-{version}-exit.log").write_text(record.strip(),encoding="utf8")
            print(record.strip()[:400])
            if "APP CRASH(NATIVE)" in record:
                try:
                    trace=phone("shell",f'logcat -b crash -d -s DEBUG:F | grep -F "pid: {pid}, " | grep -F ">>> {pkg} <<<" | tail -1')
                    match=re.search(r"\s(\d+)\s+\d+\s+F DEBUG\s*:",trace)
                    if match:
                        trace=phone("logcat","-b","crash","--pid="+match[1],"-d","-s","DEBUG:F")
                        if f"pid: {pid}, " in trace and f">>> {pkg} <<<" in trace:
                            lines=[s for s in trace.splitlines() if re.search(r"DEBUG\s*:\s*(?:Cmdline: |pid: |signal |#\d+ pc )",s)]
                            (OUT/"managed"/f"apk-{version}-crash.log").write_text("\n".join(lines[:40]),encoding="utf8")
                            print("Falha nativa no Poco. Registro da pilha salvo.")
                except (OSError,subprocess.SubprocessError):
                    print("O Android não disponibilizou a pilha da falha.")
        raise SystemExit("Sem resultado ARM64.")
    line=log.rsplit("ARM64 ",1)[-1].splitlines()[0]
    stats=json.loads(log.rsplit("Frames ",1)[-1].splitlines()[0])
    gpu=log.rsplit("GPU ",1)[-1].splitlines()[0]
    samples=re.findall(r"Surface (\d+) nonblack=(\d+)",log)
    sample=samples[-1] if samples else None
    if not gpu.startswith("level=b000") or line.split("|")[-3:]!=["1","2977","2977"]:
        raise SystemExit("Inicialização incompleta.")
    missing=re.search(r"Missing ([^\r\n]+)",log)
    exception=re.search(r"Exception ([^\r\n]+)",log)
    from managed_inputs import OPTIONAL,decode_scene_stats
    stats=decode_scene_stats(stats,len(OPTIONAL))
    resumed=re.search(r"Resumed (\d+)",log)
    report.update(resumed_handlers=int(resumed[1]) if resumed else None,scene_read_bytes=dict(zip(OPTIONAL,stats[5:])),
        missing_files=missing[1].split(", ") if missing else [],
        managed_exception=exception[1] if exception else None)
    report.update(package=pkg,version=version,apk_sha256=want,native_status=line,gpu=gpu,
        presents=stats[0],draws=stats[1],shaders=stats[2],shader_failures=stats[3],
        requested_scene_mask=stats[4],scene_bytes=stats[5:],gameplay_verified=False,
        pixel_copy_status=int(sample[0]) if sample else None,
        nonblack_samples=int(sample[1]) if sample and sample[0]=="0" else None)
    (OUT/"managed"/f"apk-{version}-test.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    if line.split("|")[0]=="2":
        raise SystemExit("Função Win64 pendente em "+line.split("|")[1]+" no quadro "+str(stats[0])+".")
    if report["managed_exception"] and line.split("|")[1]=="exception requires unwind":
        raise SystemExit(f"Exceção no quadro {stats[0]}. "+report["managed_exception"])
    if not all(stats[5:8]):raise SystemExit("O Unity ainda não leu os três arquivos de inicialização da cena.")
    if not stats[0]:raise SystemExit("O Unity ainda não apresentou um quadro.")
    if not sample or sample[0]!="0": raise SystemExit("Falta confirmar a imagem da superfície no Android.")
    if line.split("|")[1]=="scene data unavailable":
        raise SystemExit("Cena pendente. Faltam "+", ".join(report["missing_files"]))
    if line.split("|")[1]=="recursive missing resource":
        index=int(line.split("|")[3],16)
        raise SystemExit("Busca recursiva interrompida. Arquivo ausente em oriwotw_Data — "+OPTIONAL[index])
    if not int(sample[1]) or not stats[1]:raise SystemExit("Sem imagem de jogo confirmada no Poco.")
    print("Quadros conferidos. Jogabilidade ainda não validada.")
if __name__=="__main__":main()
