"""Launch only the locally verified 0.20.53 transfer trial on the POCO."""
import argparse
import hashlib
import json
from pathlib import Path
from phone_test import device
from poco_reuse import PACKAGE, start


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check-only", action="store_true")
    args = p.parse_args()
    folder = Path(__file__).resolve().parents[1]/"build/dx-android/stage-updates"
    receipt = json.loads((folder/"install.json").read_text(encoding="utf8"))
    with (folder/"Ori-Diagnostico-0.20.53.apk").open("rb") as f:
        h = hashlib.sha256()
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    if (receipt["package"] != PACKAGE or receipt["version"] != "0.20.53"
            or not receipt["installed_verified"] or receipt["apk_sha256"] != h.hexdigest()):
        raise SystemExit("Pacote experimental local diferente do recibo de instalação.")
    phone, info = device()
    path = phone("shell", "pm", "path", PACKAGE).removeprefix("package:")
    if not path.startswith("/") or phone("shell", "sha256sum", path).split()[0] != h.hexdigest():
        raise SystemExit("O pacote instalado no Poco mudou. Jogo mantido como está.")
    print("0.20.53 experimental", h.hexdigest())
    if not args.check_only:
        start("resources-base", connected=(phone, info))


if __name__ == "__main__":
    main()
