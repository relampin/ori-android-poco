"""Start a 720p presentation trial without replacing data."""
import argparse
import re
from phone_test import device

PACKAGE="com.poiopro.orinative"


def start(mode,*,connected=None):
    phone,info=connected if connected is not None else device()
    if info["model"]!="2311DRK48I":
        raise SystemExit("Modelo diferente do POCO testado.")
    state=phone("shell","dumpsys window policy | grep showing= | head -1")
    if "showing=false" not in state:
        raise SystemExit("Para iniciar, o aparelho precisa estar desbloqueado.")
    version=phone("shell",f"dumpsys package {PACKAGE} | grep versionName | head -1")
    version=version.strip().removeprefix("versionName=")
    if version not in ("0.20.33","0.20.34","0.20.35","0.20.37","0.20.38","0.20.39","0.20.40","0.20.41","0.20.42","0.20.43","0.20.44","0.20.45","0.20.46","0.20.47"):
        raise SystemExit("Use uma das versões 0.20.33 a 0.20.35 ou 0.20.37 a 0.20.47 com reuso.")
    if phone("shell",f"pidof {PACKAGE} || true"):
        raise SystemExit("O jogo já está rodando. A execução atual foi preservada.")
    args=["--ez","autocheck","true","--ez","inspectpasses","false","--ez","inspectactor","false"]
    if mode=="compare":
        args+=["--ez","presentbench","true"]
    else:
        args+=["--ez","reusepresent","true"]
    if mode in ("workers","textures"):
        if version not in ("0.20.37","0.20.38","0.20.39","0.20.40","0.20.41","0.20.42","0.20.43","0.20.44","0.20.45","0.20.46","0.20.47"):
            raise SystemExit("O diagnóstico de tarefas e o teste de texturas requerem as versões 0.20.37 a 0.20.47.")
        args+=["--ez","workercost" if mode=="workers" else "parallelbc7","true"]
    if mode in ("scheduler","pooltextures"):
        if version not in ("0.20.41","0.20.42","0.20.43","0.20.44","0.20.45","0.20.46","0.20.47"):raise SystemExit("O escalonador requer a 0.20.41 a 0.20.47.")
        args+=["--es","nativejobs","copy" if mode=="scheduler" else "textures"]
    if mode in ("split","splitcost","splitorder"):
        if version not in ("0.20.44","0.20.45","0.20.46","0.20.47"):raise SystemExit("O executor de desenho por lotes requer a 0.20.44 a 0.20.47.")
        args+=["--es","nativejobs",mode]
    if mode=="dual":
        if version not in ("0.20.42","0.20.43","0.20.44","0.20.45","0.20.46","0.20.47"):raise SystemExit("O teste das tarefas 0 e 11 requer a 0.20.42 a 0.20.47.")
        args+=["--es","nativejobs","dual"]
    if mode in ("logicmain","logicmaincost","logicmainplay") and version!="0.20.47":
        raise SystemExit("Requer o APK 0.20.47.")
    if mode in ("logicpair","logicpaircost","logicblock","logicblockcost","logicscan","logicscancost","logicduo","logictrio","logicduoplay","logictrioplay") and version not in ("0.20.46","0.20.47"):
        raise SystemExit("O teste da lógica principal requer a 0.20.46 ou 0.20.47.")
    if mode in ("logic610","logic610cost") and version not in ("0.20.45","0.20.46","0.20.47"):
        raise SystemExit("O teste de preparação requer a 0.20.45 a 0.20.47.")
    if mode in ("logicmain","logicmaincost","logicmainplay","logic330","logic426","logic330cost","logic426cost","logic610","logic610cost","logicpair","logicpaircost","logicblock","logicblockcost","logicscan","logicscancost","logicduo","logictrio","logicduoplay","logictrioplay"):
        if version not in ("0.20.43","0.20.44","0.20.45","0.20.46","0.20.47"):raise SystemExit("O teste de lógica requer a 0.20.43 a 0.20.47.")
        args+=["--es","nativejobs",mode.removesuffix("cost")]
        if mode.endswith("cost"):args+=["--ez","workercost","true"]
    if mode=="profile":
        if version not in ("0.20.40","0.20.41","0.20.42","0.20.43","0.20.44","0.20.45","0.20.46","0.20.47"):
            raise SystemExit("O perfil de funções por tarefa requer a 0.20.40 a 0.20.47.")
        args+=["--ez","samplecpu","true"]
    if mode=="diagnose":
        args+=["--ez","presentprobe","true"]
    launch=phone("shell","am","start","-W","-n",PACKAGE+"/.MainActivity",*args)
    pid=phone("shell",f"pidof {PACKAGE} || true")
    if "Status: ok" not in launch or not re.fullmatch(r"\d+",pid):
        raise SystemExit("O Android não confirmou a inicialização.")
    print("POCO X6 Pro",version,mode,"720p","PID",pid)
    return int(pid)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("compare","diagnose","reuse","workers","textures","profile","scheduler","pooltextures","dual","split","splitorder","splitcost","logicmain","logicmaincost","logicmainplay","logic330","logic426","logic330cost","logic426cost","logic610","logic610cost","logicpair","logicpaircost","logicblock","logicblockcost","logicscan","logicscancost","logicduo","logictrio","logicduoplay","logictrioplay"))
    start(parser.parse_args().mode)
