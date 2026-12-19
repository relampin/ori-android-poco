"""Redirect one verified BC7 call site, keeping the original routine for fallback."""
import subprocess
from boot import BIN,SRC,FLAGS
from mobile_unity import mobile,source,digest,low
from hot_unity import exports

def build(rcpc=False):
    checks={
        source/"chunk_0283.c":"f8906326050044f869de309a5b932c86664223b6c31a7021bd804926466f808e",
        source/"chunk_0286.c":"06eb48422fec6fcd9ff4077e9da76f0e19ab6b35f32d80e8e74f0e2df68159b0",
        SRC/"third_party/bcdec/bcdec.h":"134520764d96f70a27db814173616c89ad85db95fbd3328417c7a8c77e7ca189"
    }
    for p,h in checks.items():
        if digest(p)!=h:raise RuntimeError("BC7 input changed: "+p.name)
    name="chunk_0283.o"
    names=(mobile/"objects.rsp").read_text().splitlines()
    if names.count(name)!=1:raise RuntimeError("Unexpected Unity modules")
    import json
    for n in names:
        if digest(mobile/n)!=json.loads((mobile/n).with_suffix(".json").read_text())["obj"]:
            raise RuntimeError("Regenerate mobile Unity module "+n)
    def run(*args):
        subprocess.run(args,cwd=mobile,check=True,**low)
    run(BIN/"llvm-objcopy.exe","--redefine-sym","F_160768840=ori_bc7",name,"mobile_caller.o")
    run(*FLAGS,"-fhosted","-fno-strict-aliasing","-fwrapv","-ffp-contract=off",
        *(["-DORI_BC7_THREADS","-DORI_NATIVE_JOBS"] if rcpc else []),
        "-c",SRC/"managed/mobile_bc7.c","-o","bc7.o")
    names[names.index(name)]="mobile_caller.o"
    expected=exports(mobile/"code.o")+["ori_bc7","ori_bc7_blocks"]
    if rcpc:
        import mobile_logic
        for unit in mobile_logic.LOOPS:
            obj=mobile_logic.build(unit)
            if unit==330:
                import mobile_main
                obj=mobile_main.build(obj)
                expected.extend([mobile_main.BASE,mobile_main.FAST])
            if unit==426:
                import mobile_pair
                obj=mobile_pair.build(obj)
                expected.extend([mobile_pair.BASE,mobile_pair.FAST,mobile_pair.LEAF,mobile_pair.NATIVE])
            names[names.index(f"chunk_{unit:04}.o")]=obj.name
        import mobile_scan
        names[names.index(mobile_scan.UNIT)]=mobile_scan.build().name
        expected.extend([mobile_scan.BASE,mobile_scan.FAST])
        import mobile_rcpc as trial
        ref,alt=trial.build()
        names[names.index(trial.UNIT)]=ref.name
        names.extend([alt.name,trial.build_prepared().name])
        expected.remove(trial.NAME)
        expected.extend(["ori_standard_copy","ori_rcpc_copy","ori_prep_copy"])
    (mobile/"textures.rsp").write_text("\n".join([*names,"bc7.o"]))
    run(BIN/"ld.lld.exe","-r","-o","textures.tmp","@textures.rsp")
    tmp=mobile/"textures.tmp"
    undefined=subprocess.check_output([BIN/"llvm-nm.exe","-u",tmp],text=True)
    if "ori_bc7" in undefined or "F_160768840" in undefined:raise RuntimeError("BC7 link incomplete")
    if sorted(expected)!=exports(tmp):
        raise RuntimeError("Unexpected mobile symbols")
    target=mobile/("textures-rcpc.o" if rcpc else "textures.o")
    tmp.replace(target)
    print("BC7 fast path linked. Object exports checked.")
    return target

if __name__=="__main__":build()
