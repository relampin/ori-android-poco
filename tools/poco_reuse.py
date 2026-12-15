"""Start the installed experimental mode without replacing data."""
import argparse
import re
from phone_test import device

PACKAGE="com.poiopro.orinative"


def start(mode,fullhd=False):
    phone,info=device()
    if info["model"]!="2311DRK48I":
        raise SystemExit("Modelo diferente do POCO testado.")
    state=phone("shell","dumpsys window policy | grep showing= | head -1")
    if "showing=false" not in state:
        raise SystemExit("Para iniciar, o aparelho precisa estar desbloqueado.")
    version=phone("shell",f"dumpsys package {PACKAGE} | grep versionName | head -1")
    version=version.strip().removeprefix("versionName=")
    if version not in ("0.20.33","0.20.34","0.20.35") or (fullhd and version!="0.20.35"):
        raise SystemExit("Para o teste de 1080p com blocos menores use a 0.20.35.")
    if phone("shell",f"pidof {PACKAGE} || true"):
        raise SystemExit("O jogo já está rodando. A execução atual foi preservada.")
    args=["--ez","autocheck","true","--ez","inspectpasses","false","--ez","inspectactor","false"]
    if fullhd:args+=["--ez","fullhd","true","--ez","pool8","true"]
    if mode=="compare":
        args+=["--ez","presentbench","true"]
    else:
        args+=["--ez","reusepresent","true"]
    if mode=="diagnose":
        args+=["--ez","presentprobe","true"]
    launch=phone("shell","am","start","-W","-n",PACKAGE+"/.MainActivity",*args)
    pid=phone("shell",f"pidof {PACKAGE} || true")
    if "Status: ok" not in launch or not re.fullmatch(r"\d+",pid):
        raise SystemExit("O Android não confirmou a inicialização.")
    print("POCO X6 Pro",version,mode,"1080p" if fullhd else "720p","PID",pid)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("compare","diagnose","reuse"))
    parser.add_argument("--fullhd",action="store_true")
    args=parser.parse_args()
    start(args.mode,args.fullhd)
