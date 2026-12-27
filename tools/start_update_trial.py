"""Launch the locally verified staged DXVK path on the POCO."""
import argparse
import hashlib
import json
from pathlib import Path
from phone_test import device
from poco_reuse import LOGIC_BATCHES, PACKAGE, start


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check-only", action="store_true")
    p.add_argument("--mode", choices=("resources-base","resources-base-timing",*LOGIC_BATCHES),
                   default="resources-base")
    args = p.parse_args()
    phone, info = device()
    version = phone("shell",f"dumpsys package {PACKAGE} | grep versionName | head -1").strip().removeprefix("versionName=")
    if version not in ("0.20.53","0.20.54") or (version=="0.20.53" and args.mode in LOGIC_BATCHES):
        raise SystemExit("Versão incompatível com o teste solicitado.")
    folder = Path(__file__).resolve().parents[1]/"build"
    record = folder/"managed"/f"apk-{version}-install.json"
    if version=="0.20.53":
        folder = folder/"dx-android/stage-updates"
        record = folder/"install.json"
    receipt = json.loads(record.read_text(encoding="utf8"))
    with (folder/f"Ori-Diagnostico-{version}.apk").open("rb") as f:
        h = hashlib.sha256()
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    if (receipt["package"] != PACKAGE or receipt["version"] != version
            or not receipt["installed_verified"] or receipt["apk_sha256"] != h.hexdigest()):
        raise SystemExit("Pacote experimental local diferente do recibo de instalação.")
    path = phone("shell", "pm", "path", PACKAGE).removeprefix("package:")
    if not path.startswith("/") or phone("shell", "sha256sum", path).split()[0] != h.hexdigest():
        raise SystemExit("O pacote instalado no Poco mudou. Jogo mantido como está.")
    print(version, args.mode, h.hexdigest())
    if not args.check_only:
        start(args.mode, connected=(phone, info))


if __name__ == "__main__":
    main()
