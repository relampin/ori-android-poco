"""Run the draw-selection logic under ARM64 with fake context and shader keys."""
from pathlib import Path
import subprocess
import tempfile

import lief
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_LR, UC_ARM64_REG_SP

from build import ROOT, BIN


def main():
    source = (ROOT / "android/dx/actor_probe.h").read_text(encoding="utf8")
    body = source[source.index("static bool actorCandidate("):source.index("// A staging copy")]
    fields = source[source.index("struct ActorStats"):source.index("static thread_local ActorStats")]
    cpp = fields + """
    struct { unsigned frame; } pass;
    ActorStats actor;
    const int D3D11_DEVICE_CONTEXT_IMMEDIATE = 0;
    struct ID3D11DeviceContext {
        int kind;
        unsigned key;
        int GetType(){return kind;}
    };
    void oriActorKeys(ID3D11DeviceContext *c, unsigned *v, unsigned *p){ *p=c->key; }
    """ + body + """
    extern "C" unsigned check(unsigned magic) {
        unsigned vs=0, ps=0;
        ID3D11DeviceContext ctx{0,0};
        pass.frame=magic;
        if(actorCandidate(&ctx,13,48600,vs,ps))return 1;
        if(actorCandidate(&ctx,12,48599,vs,ps))return 2;
        if(!actorCandidate(&ctx,12,48600,vs,ps))return 3;
        if(!actorCandidate(&ctx,20,48600,vs,ps))return 4;
        ctx.kind=1;
        if(actorCandidate(&ctx,12,48600,vs,ps))return 5;
        if(actor.matched!=3 || actor.indexed!=4 || actor.series!=2)return 6;
        ctx.kind=0;
        ctx.key=0xdc45c97c;
        if(actorCandidate(&ctx,12,30,vs,ps))return 7;
        pass.frame=7000;
        if(!actorCandidate(&ctx,39,0,vs,ps) || ps!=ctx.key)return 8;
        if(!actorCandidate(&ctx,20,7,vs,ps))return 9;
        if(actorCandidate(&ctx,12,48600,vs,ps))return 10;
        if(actor.shaders!=3 || actor.series!=4 || actor.indirect!=1)return 11;
        actorCandidate(&ctx,41,1,vs,ps);
        actorCandidate(&ctx,37,1,vs,ps);
        return actor.dispatch==1 && actor.so==1 ? 0 : 12;
    }
    """
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe"
        subprocess.run([BIN/"clang++.exe", "--target=aarch64-linux-android28", "-std=c++17",
                        "-O1", "-static", "-nostdlib", "-Wl,-e,check", "-Wl,--image-base=0x4000000",
                        "-x", "c++", "-", "-o", path], input=cpp, text=True, check=True)
        binary = lief.parse(str(path))
        uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        uc.mem_map(0x4000000, 0x100000)
        for seg in binary.segments:
            if seg.type.name == "LOAD":
                uc.mem_write(seg.virtual_address, bytes(seg.content))
        uc.reg_write(UC_ARM64_REG_X0, 6999)
        uc.reg_write(UC_ARM64_REG_LR, 0x40f0000)
        uc.reg_write(UC_ARM64_REG_SP, 0x40ff000)
        uc.emu_start(binary.entrypoint, 0x40f0000, count=10000)
        assert uc.reg_read(UC_ARM64_REG_X0) == 0, uc.reg_read(UC_ARM64_REG_X0)
    print("ARM64 actor probe: direct, instanced, deferred, shader-only, cap and counters passed.")


def check_report():
    from audit_actor import summarize
    rows = ["ActorWindow frame=200 indexed=50 matched=1", "ActorWindow frame=400 indexed=90 matched=4"]
    for ib, ps, hr, samples in [("a5b64871", "dc45c97c", 0, 10), ("d9c427ca", "a267c4eb", 0, 5),
                                ("d9c427ca", "dc45c97c", 1, -1), ("d9c427ca", "1d39f8f6", 0, 0),
                                ("d9c427ca", "85a4b315", 0, 46)]:
        rows.append(f"ActorMesh frame=300 ib={ib} ps={ps}")
        rows.append(f"ActorCoverage frame=300 ps={ps} hr={hr} samples={samples}")
    rows.append("ActorMesh frame=301 ib=d9c427ca ps=1d5bb719")
    result = summarize("\n".join(rows), 185)
    assert result["full_windows"] == 1 and result["indexed_draws"] == 90
    assert result["body_main_confirmed"] == 4 and result["coverage_unknown"] == 2
    assert result["coverage_nonzero"] == result["coverage_zero"] == 1
    print("Frame boundaries, mesh and material identity, unavailable and zero coverage passed.")


if __name__ == "__main__":
    main()
    check_report()
