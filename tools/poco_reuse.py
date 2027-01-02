"""Start a POCO presentation trial without replacing data."""
import argparse
import re
from phone_test import device

PACKAGE="com.poiopro.orinative"


VERSIONS={f"0.20.{n}":n for n in range(33,58) if n!=36}
PGO_VERSIONS=("0.20.56","0.20.57")
LOGIC_BATCHES={f"resources-{batch}{suffix}":(batch,unit,bool(suffix))
               for batch,unit in (("wide",2540),("wide330",2541)) for suffix in ("","-timing")}
RESOURCE_MODES={f"resources-{mode}{suffix}":(mode,bool(suffix))
                for mode in ("base","read","bc7","both") for suffix in ("","-timing")}
LOGIC_RELEASES={
    name+suffix:version
    for version,names,suffixes in (
        (43,("logic330","logic426"),("","cost")),
        (45,("logic610",),("","cost")),
        (46,("logicpair","logicblock","logicscan"),("","cost")),
        (46,("logicduo","logictrio"),("","play")),
        (47,("logicmain",),("","play","cost")),
        (48,("logicwide",),("","play","cost")),
        (49,("logicrender",),("","play","cost")),
        (49,("logiclanes",),("","cost")),
        (51,("logicnative",),("","play","cost")),
    )
    for name in names for suffix in suffixes
}


def start(mode,*,connected=None,stream_hints=False,log_big=False,paired=None,cool_title=False,
          startup_present=False,screen_rest=False):
    phone,info=connected if connected is not None else device()
    if info["model"]!="2311DRK48I":
        raise SystemExit("Modelo diferente do POCO testado.")
    state=phone("shell","dumpsys window policy | grep showing= | head -1")
    if "showing=false" not in state:
        raise SystemExit("Para iniciar, o aparelho precisa estar desbloqueado.")
    version=phone("shell",f"dumpsys package {PACKAGE} | grep versionName | head -1")
    version=version.strip().removeprefix("versionName=")
    release=version
    if screen_rest:
        if release!="0.20.57-pgo-use" or paired!=1080 or not cool_title or startup_present:
            raise ValueError("Screen rest requires a separate 0.20.57-pgo-use Full HD title trial")
        if int(phone("shell","getprop ro.build.version.sdk"))<34:
            raise ValueError("Screen rest requires API 34 or newer")
    if startup_present and (release!="0.20.57-pgo-use" or paired!=1080 or not cool_title):
        raise ValueError("Startup presentation requires 0.20.57-pgo-use, --paired 1080 and --cool-title")
    if paired is not None and (release not in {v+"-pgo-use" for v in PGO_VERSIONS} or paired not in (720,1080)
                               or mode!="resources-wide" or log_big or stream_hints):
        raise ValueError("Paired FPS requires a supported PGO-use APK and clean resources-wide")
    base,_,suffix=version.partition("-")
    training=base in PGO_VERSIONS and suffix=="pgo-train"
    if base in PGO_VERSIONS and suffix in ("pgo-train","apa","pgo-use"):
        if mode not in ("resources-wide","resources-wide330"):
            raise SystemExit("Use resources-wide or resources-wide330 for this diagnostic APK.")
        version=base
    if version not in VERSIONS:
        raise SystemExit("Use uma das versões 0.20.33 a 0.20.35 ou 0.20.37 a 0.20.57 com reuso.")
    if phone("shell",f"pidof {PACKAGE} || true"):
        raise SystemExit("O jogo já está rodando. A execução atual foi preservada.")
    args=["--ez","autocheck","true","--ez","inspectpasses","false","--ez","inspectactor","false"]
    if training:args+=["--ez","pgoTraining","true"]
    if cool_title:
        if mode!="resources-wide" or not (training or paired is not None):
            raise ValueError("Title cooldown requires explicit training or a paired PGO session")
        args+=["--ez","pgoCoolTitle","true"]
    if paired is not None:
        args+=["--ez","pgoCompare","true"]
        if startup_present:args+=["--ez","startupPresent","true"]
        if screen_rest:args+=["--ez","pgoScreenRest","true"]
        if paired==1080:
            args+=["--ez","fullhd","true","--ez","pool8","true"]
    if log_big:
        if mode != "logic-compare":
            raise ValueError("Large allocation logs are diagnostic only")
        args+=["--ez","logbig","true"]
    if stream_hints:
        if VERSIONS[version]<50 or mode not in ("logicrender","logicrenderplay","logicrendercost",
                                              "logicnative","logicnativeplay","logicnativecost"):
            raise SystemExit("Leitura antecipada requer a 0.20.50 ou superior e um ensaio compatível.")
        args+=["--ez","streamhints","true"]
    if mode == "logic-compare":
        if VERSIONS[version]<55:raise SystemExit("A comparação requer a 0.20.55 ou superior.")
        args+=["--es","nativejobs","logicsteady","--es","resources","base",
               "--es","logicbatch","compare","--ez","resourcetiming","true"]
    if mode in RESOURCE_MODES or mode in LOGIC_BATCHES:
        if VERSIONS[version]<52:raise SystemExit("O teste de recursos requer a 0.20.52 ou superior.")
        if mode in LOGIC_BATCHES:
            if VERSIONS[version]<54:raise SystemExit("O lote de lógica requer a 0.20.54 ou superior.")
            batch,_,timing=LOGIC_BATCHES[mode]
            choice="base"
            args+=["--es","logicbatch",batch]
        else:choice,timing=RESOURCE_MODES[mode]
        args+=["--es","nativejobs","logicsteady","--es","resources",choice]
        if timing:args+=["--ez","resourcetiming","true"]
    if mode=="compare":
        args+=["--ez","presentbench","true"]
    else:
        args+=["--ez","reusepresent","true"]
    if mode in ("workers","textures"):
        if VERSIONS[version]<37:
            raise SystemExit("O diagnóstico de tarefas e o teste de texturas requerem as versões 0.20.37 a 0.20.57.")
        args+=["--ez","workercost" if mode=="workers" else "parallelbc7","true"]
    if mode in ("scheduler","pooltextures"):
        if VERSIONS[version]<41:raise SystemExit("O escalonador requer a 0.20.41 a 0.20.57.")
        args+=["--es","nativejobs","copy" if mode=="scheduler" else "textures"]
    if mode in ("split","splitcost","splitorder"):
        if VERSIONS[version]<44:raise SystemExit("O executor de desenho por lotes requer a 0.20.44 a 0.20.57.")
        args+=["--es","nativejobs",mode]
    if mode=="dual":
        if VERSIONS[version]<42:raise SystemExit("O teste das tarefas 0 e 11 requer a 0.20.42 a 0.20.57.")
        args+=["--es","nativejobs","dual"]
    if mode in LOGIC_RELEASES:
        if VERSIONS[version]<LOGIC_RELEASES[mode]:
            raise SystemExit(f"{mode} requer a versão 0.20.{LOGIC_RELEASES[mode]} ou posterior.")
        args+=["--es","nativejobs",mode.removesuffix("cost")]
        if mode.endswith("cost"):args+=["--ez","workercost","true"]
    if mode=="profile":
        if VERSIONS[version]<40:
            raise SystemExit("O perfil de funções por tarefa requer a 0.20.40 a 0.20.57.")
        args+=["--ez","samplecpu","true"]
    if mode=="diagnose":
        args+=["--ez","presentprobe","true"]
    launch=phone("shell","am","start","-W","-n",PACKAGE+"/.MainActivity",*args)
    pid=phone("shell",f"pidof {PACKAGE} || true")
    if "Status: ok" not in launch or not re.fullmatch(r"\d+",pid):
        raise SystemExit("O Android não confirmou a inicialização.")
    print("POCO X6 Pro",release,mode,f"{paired or 720}p","PID",pid)
    return int(pid)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("compare","diagnose","reuse","workers","textures","profile","scheduler","pooltextures","dual","split","splitorder","splitcost","logic-compare",*LOGIC_RELEASES,*RESOURCE_MODES,*LOGIC_BATCHES))
    parser.add_argument("--paired", type=int, choices=(720,1080))
    parser.add_argument("--cool-title", action="store_true")
    parser.add_argument("--startup-present", action="store_true")
    parser.add_argument("--screen-rest", action="store_true")
    args=parser.parse_args()
    start(args.mode,paired=args.paired,cool_title=args.cool_title,
          startup_present=args.startup_present,screen_rest=args.screen_rest)
