"""Test the signed APK's actual Java/JNI classes on an offscreen image queue."""
from build import OUT,ROOT,LOCAL
from phone_test import device, ADB
from poco_progress import PROBE_TAGS, read_probe_stream, save_probe_logs
import threading
from test_managed import digest
from test_poco import pkg,REMOTE
from managed_inputs import OPTIONAL,SUPPLIED
from xml.etree.ElementTree import parse
import subprocess,os,json,uuid,re,sys

def main():
    if sys.argv[1:] not in ([],["--inspect-passes"],["--inspect-fade"],["--inspect-blur"],["--inspect-frames"],["--inspect-prologue"]):raise SystemExit("Use --inspect-passes, --inspect-frames, --inspect-prologue, --inspect-fade ou --inspect-blur para o teste limitado.")
    fade="--inspect-fade" in sys.argv
    blur="--inspect-blur" in sys.argv
    route="--inspect-prologue" in sys.argv
    previews=route or "--inspect-frames" in sys.argv
    bounded=previews or blur or fade or "--inspect-passes" in sys.argv
    b=OUT/"managed"
    ver=parse(ROOT/"android/managed/AndroidManifest.xml").getroot().attrib["{http://schemas.android.com/apk/res/android}versionName"]
    run=ver+("-prologue" if route else "-fade" if fade else "-blur" if blur else "")
    receipt=json.loads((b/f"apk-{ver}-install.json").read_text())
    phone,report=device()
    if report["model"]!="2311DRK48I":raise SystemExit("Unexpected device")
    def check_screen():
        # A user may open the regular app during the file hashes. Do not run two Unity players.
        if phone("shell",f"dumpsys window | grep mCurrentFocus | grep -F '{pkg}/' || true"):
            raise SystemExit("O Ori já está aberto na tela. O teste separado não foi iniciado.")
    check_screen()
    base=phone("shell","pm","path",pkg).removeprefix("package:")
    if not re.fullmatch(r"/data/app/[-_.A-Za-z0-9=/~]+/base.apk",base):raise SystemExit("Unexpected base APK")
    actual=phone("shell","sha256sum",base).split()[0]
    if actual!=receipt["apk_sha256"] or actual!=digest(OUT/f"Ori-Diagnostico-{ver}.apk"):raise SystemExit("Build mismatch")
    libs=base.rsplit("/",1)[0]+"/lib/arm64"
    folder=f"/sdcard/Android/data/{pkg}/files/"
    for name,(_,want) in {**REMOTE,**SUPPLIED}.items():
        if phone("shell","sha256sum",folder+name).split()[0]!=want:raise SystemExit("Data mismatch "+name)
    mask=sum(1<<OPTIONAL.index(name) for name in SUPPLIED)
    tmp=b/"surfacecheck"
    tmp.mkdir(exist_ok=True)
    classes=b/"apk/classes"
    jar=LOCAL/"android-35/android.jar"
    subprocess.run(["javac","-encoding","UTF-8","--release","8","-cp",os.pathsep.join(map(str,(jar,classes))),"-d",tmp,ROOT/"tools/SurfaceCheck.java",ROOT/"tools/FadeProbe.java"],check=True)
    subprocess.run(["java","-cp",LOCAL/"android-15/lib/d8.jar","com.android.tools.r8.D8","--min-api","28","--lib",jar,"--classpath",classes,"--output",tmp,*tmp.rglob("*.class")],check=True)
    remote="/data/local/tmp/ori-surface-"+uuid.uuid4().hex+".dex"
    scratch=remote+".cache"
    serial=phone("get-serialno")
    stop=threading.Event()
    workers=[]
    snapshots=b/"device-runs"
    snapshots.mkdir(parents=True,exist_ok=True)
    def snapshot(pid):
        try:
            raw=phone("logcat","--pid",pid,"-d","-v","threadtime","-s",*(tag+":I" for tag in PROBE_TAGS))
            save_probe_logs(snapshots,run,pid,raw)
        except (OSError,subprocess.SubprocessError) as error:
            print("Coleta parcial indisponível.",type(error).__name__,flush=True)
    def start_capture(pid):
        def watch():
            while not stop.is_set():
                snapshot(pid)
                stop.wait(12)
        print("Processo de diagnóstico",pid,flush=True)
        worker=threading.Thread(target=watch,daemon=True)
        workers.append(worker)
        worker.start()
    phone("shell","mkdir","-m","700",scratch)
    try:
        phone("push",tmp/"classes.dex",remote)
        phone("shell","chmod","444",remote)
        check_screen()
        print("Verificando o APK instalado no ImageReader do Android",flush=True)
        command=[ADB,"-s",serial,"shell","CLASSPATH="+remote+":"+base,"LD_LIBRARY_PATH="+libs,
            "ORI_ARENA_CACHE_DIR="+scratch,"ORI_SHADER_CACHE_DIR="+scratch,"timeout","900" if bounded else "1800",
            "app_process","-Djava.library.path="+libs,"/system/bin",pkg+".SurfaceCheck",folder,str(mask),
            *(["prologue" if route else "fade" if fade else "blur" if blur else "frames" if previews else "inspect"] if bounded else []),"2>&1"]
        with subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                              text=True,encoding="utf8",errors="replace") as proc:
            out=read_probe_stream(proc.stdout,b/f"surface-{run}.log",start_capture)
            rc=proc.wait()
    finally:
        stop.set()
        for worker in workers:worker.join()
        try:
            if previews:
                console=b/f"surface-{run}.log"
                logs=console.read_text(encoding="utf8") if console.is_file() else ""
                probe=re.search(r"(?m)^ProbePID ([1-9]\d{0,7})\s*$",logs)
                for n in (range(10001,10013) if route else (1,2600,3500,4200,5250,5800)):
                    name=f"frame-{n}.png"
                    local=re.search(rf"(?m)^QueuePreview {n} (\d+)$",logs)
                    if probe and local and 0<int(local[1])<=2_000_000:
                        path=snapshots/f"surface-{run}-{probe[1]}-{name}"
                        try:
                            phone("pull",scratch+"/"+name,str(path))
                            if path.stat().st_size!=int(local[1]):print("Miniatura incompleta",n)
                        except (OSError,subprocess.SubprocessError):print("Miniatura indisponível",n)
                    phone("shell","rm","-f",scratch+"/"+name)
            phone("shell","rm","-f",remote)
            phone("shell","rmdir",scratch)
        except subprocess.SubprocessError:
            print("Limpeza USB pendente para a execução",remote,flush=True)
    pid=re.search(r"(?m)^ProbePID ([1-9]\d{0,7})\s*$",out)
    if pid:
        snapshot(pid[1])
        for tag in PROBE_TAGS:
            src=snapshots/f"surface-{run}-{pid[1]}-{tag}.log"
            if src.is_file():
                (b/f"surface-{run}-{tag}.log").write_bytes(src.read_bytes())
    print(out[-800:])
    if rc:raise SystemExit(f"Teste interrompido (código {rc}). Os registros recebidos foram preservados.")
    cut=re.search(r"(?m)^Bounded (\d+) (\d+)\s*$",out)
    if fade and "Isolated title fade probe" not in out:raise SystemExit("Teste isolado não iniciado.")
    if cut and bounded:
        samples=re.search(r"(?m)^Samples (\d+) (\d+) (\d+)\s*$",out)
        if not samples or int(samples[1])==0 or int(cut[1])<6050:raise SystemExit("Teste limitado incompleto.")
        report.update(surface="Android ImageReader, offscreen",apk_sha256=actual,version=ver,
            stop="diagnostic limit",temporary_title_fade_disabled=fade,presents=int(cut[1]),shaders=int(cut[2]),images=int(samples[1]),
            nonblack_frames=int(samples[2]),varied_frames=int(samples[3]),gameplay_verified=False)
        if route:
            from poco_live import prologue_result
            if not pid:raise SystemExit("Processo de teste não identificado.")
            assets=snapshots/f"surface-{run}-{pid[1]}-OriAssets.log"
            report.update(prologue_result(out,assets.read_text(encoding="utf8")))
        if blur:report["experimental_relay_requested"]={"4200":["blur"],"5500":["blur","post"]}
        (b/f"apk-{run}-offscreen.json").write_text(json.dumps(report,indent=2),encoding="utf8")
        if blur:
            print("Experimento isolado. Conferir ProbeRelay, StageRelay e PrePresent antes de interpretar as contagens.")
            return
        if route:
            if not report["commands_consumed"]:raise SystemExit("Comandos incompletos no teste do prólogo.")
            print("Pedidos de abertura de níveis após 70",report["level_open_requests_after_70"])
            if not report["both_levels_requested"]:raise SystemExit("Faltou um pedido de abertura para 296 ou 288.")
        if not int(samples[3]):raise SystemExit("Sem imagem variada no teste limitado.")
        print("Imagem variada fora da tela. Falta testar no jogo.")
        return
    stats=json.loads(re.search(r"(?m)^Frames (.*)",out)[1])
    sample=list(map(int,re.search(r"(?m)^Samples (\d+) (\d+) (\d+)",out).groups()))
    line=re.search(r"(?m)^ARM64 (.*)",out)[1]
    gpu=re.search(r"(?m)^GPU (.*)",out)[1]
    from managed_inputs import decode_scene_stats
    stats=decode_scene_stats(stats,len(OPTIONAL))
    assert sample[0]>0 and stats[0]>=sample[0]
    report.update(surface="Android ImageReader, offscreen",apk_sha256=actual,version=ver,
        native_status=line,gpu=gpu,presents=stats[0],draws=stats[1],shaders=stats[2],shader_failures=stats[3],
        scene_read_bytes=dict(zip(OPTIONAL,stats[5:])),missing_files=[n for i,n in enumerate(OPTIONAL) if n in SUPPLIED and stats[4]&(1<<i) and not mask&(1<<i)],
        images=sample[0],nonblack_frames=sample[1],varied_frames=sample[2],gameplay_verified=False)
    (b/f"apk-{run}-offscreen.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    if report["missing_files"]:
        raise SystemExit("Arquivos solicitados e ausentes em oriwotw_Data — "+", ".join(report["missing_files"]))
    if not sample[1] or not stats[1]:raise SystemExit("Sem imagem de jogo confirmada.")
    print("Imagem detectada fora da tela. Jogabilidade ainda não verificada.")
if __name__=="__main__":main()
