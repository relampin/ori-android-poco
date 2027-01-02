"""Launch the locally verified staged DXVK path on the POCO."""
import argparse
import hashlib
import json
from pathlib import Path
import time
from phone_test import device
from poco_reuse import LOGIC_BATCHES, PACKAGE, start


def capture_start(phone, pid, mode, dest):
    """Retain only game tags. Keep the first launch even after logcat wraps."""
    from poco_resources import join_logs
    from poco_workers import rows
    if dest.exists():
        raise ValueError("Existing capture")
    deadline = time.monotonic() + 15*60
    previous = ""
    compare = mode == "logic-compare"
    while time.monotonic() < deadline:
        if phone("shell", f"pidof {PACKAGE} || true") != str(pid):
            raise ValueError("Process changed during startup")
        chunk = phone("shell", f"logcat -d --pid={pid} -v threadtime -s OriNative:I OriJobs:I OriPerf:I OriTextures:I")
        if len([s for s in chunk.splitlines() if s and not s.startswith("--------- ")]) >= 4:
            previous = join_logs([previous, chunk] if previous else [chunk])
            dest.write_text(previous,encoding="utf8")
            jobs = [msg for _,msg in rows(previous, pid, "OriJobs")]
            if any(msg.startswith("LogicCancel ") for msg in jobs):
                raise ValueError("Logic mode cancelled")
            if compare:
                if any(msg.startswith("BatchComplete ") for msg in jobs) and "ResourcesOff " in previous:
                    return
            elif sum(msg.startswith("PlayActive ") for msg in jobs)>=2:
                return
        time.sleep(3)
    raise ValueError("Startup capture timed out")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check-only", action="store_true")
    p.add_argument("--compact-pool",action="store_true",
                   help="Verificar a biblioteca experimental de blocos de 8 MiB da 0.20.55.")
    p.add_argument("--capture",action="store_true",help="Salvar o histórico desde a abertura até o início do percurso ou o fim da comparação.")
    p.add_argument("--mode", choices=("resources-base","resources-base-timing","logic-compare",*LOGIC_BATCHES),
                   default="resources-base")
    args = p.parse_args()
    phone, info = device()
    version = phone("shell",f"dumpsys package {PACKAGE} | grep versionName | head -1").strip().removeprefix("versionName=")
    if (version not in ("0.20.53","0.20.54","0.20.55","0.20.56","0.20.57") or (version=="0.20.53" and args.mode in LOGIC_BATCHES)
            or (args.mode=="logic-compare" and version not in ("0.20.55","0.20.56","0.20.57"))):
        raise SystemExit("Versão incompatível com o teste solicitado.")
    folder = Path(__file__).resolve().parents[1]/"build"
    record = folder/"managed"/f"apk-{version}-install.json"
    if version in ("0.20.56","0.20.57"):
        args.compact_pool=True
    elif args.compact_pool:
        if version!="0.20.55":
            raise SystemExit("A comparação com blocos menores requer a 0.20.55.")
        folder = folder/"dx-android/compact-pool"
        record = folder/"install.json"
    elif version=="0.20.53":
        folder = folder/"dx-android/stage-updates"
        record = folder/"install.json"
    receipt = json.loads(record.read_text(encoding="utf8"))
    with (folder/f"Ori-Diagnostico-{version}.apk").open("rb") as f:
        h = hashlib.sha256()
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    if (receipt["package"] != PACKAGE or receipt["version"] != version
            or (args.compact_pool and receipt.get("pool_trial_mib") != 8)
            or not receipt["installed_verified"] or receipt["apk_sha256"] != h.hexdigest()):
        raise SystemExit("Pacote experimental local diferente do recibo de instalação.")
    path = phone("shell", "pm", "path", PACKAGE).removeprefix("package:")
    if not path.startswith("/") or phone("shell", "sha256sum", path).split()[0] != h.hexdigest():
        raise SystemExit("O pacote instalado no Poco mudou. Jogo mantido como está.")
    print(version, args.mode, h.hexdigest())
    if not args.check_only:
        pid = start(args.mode, connected=(phone, info),
                    log_big=args.compact_pool and args.mode=="logic-compare")
        if args.capture:
            dest=folder/"managed/device-runs"/f"startup-{version}-{pid}-{time.time_ns()}.log"
            dest.parent.mkdir(parents=True,exist_ok=True)
            print(dest,flush=True)
            capture_start(phone,pid,args.mode,dest)


if __name__ == "__main__":
    main()
