"""Start a 720p presentation trial without replacing data."""
import argparse
import re
from phone_test import device

PACKAGE="com.poiopro.orinative"


def start(mode):
    phone,info=device()
    if info["model"]!="2311DRK48I":
        raise SystemExit("Modelo diferente do POCO testado.")
    state=phone("shell","dumpsys window policy | grep showing= | head -1")
    if "showing=false" not in state:
        raise SystemExit("Para iniciar, o aparelho precisa estar desbloqueado.")
    version=phone("shell",f"dumpsys package {PACKAGE} | grep versionName | head -1")
    version=version.strip().removeprefix("versionName=")
    if version not in ("0.20.33","0.20.34","0.20.35","0.20.36"):
        raise SystemExit("O teste requer uma versão entre 0.20.33 e 0.20.36.")
    if phone("shell",f"pidof {PACKAGE} || true"):
        raise SystemExit("O jogo já está rodando. A execução atual foi preservada.")
    args=["--ez","autocheck","true","--ez","inspectpasses","false","--ez","inspectactor","false"]
    if mode=="compare":
        args+=["--ez","presentbench","true"]
    else:
        args+=["--ez","reusepresent","true"]
    if mode=="workers":
        if version!="0.20.36":
            raise SystemExit("O diagnóstico de CPU por tarefa requer a 0.20.36.")
        args+=["--ez","workercost","true"]
    if mode=="diagnose":
        args+=["--ez","presentprobe","true"]
    launch=phone("shell","am","start","-W","-n",PACKAGE+"/.MainActivity",*args)
    pid=phone("shell",f"pidof {PACKAGE} || true")
    if "Status: ok" not in launch or not re.fullmatch(r"\d+",pid):
        raise SystemExit("O Android não confirmou a inicialização.")
    print("POCO X6 Pro",version,mode,"720p","PID",pid)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("compare","diagnose","reuse","workers"))
    start(parser.parse_args().mode)
