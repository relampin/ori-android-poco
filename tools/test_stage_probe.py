"""Exercise the real ARM64 counters with deterministic clocks and synthetic tokens."""
from pathlib import Path
import subprocess
import tempfile
import lief
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_PC, UC_ARM64_REG_LR, UC_ARM64_REG_SP, UC_ARM64_REG_X0
from build import CC, ROOT, OUT


def check_dispatch():
    table = (OUT/"dx-android/gen/dx_methods.inc").read_text(encoding="ascii")
    native = (OUT/"dx-android/gen/dx_forward.inc").read_text(encoding="ascii")
    methods = {14: "Map", 15: "Unmap", 29: "GetData", 46: "CopySubresourceRegion",
               47: "CopyResource", 48: "UpdateSubresource", 54: "GenerateMips",
               57: "ResolveSubresource", 111: "Flush"}
    for kind in (4, 6):
        assert f'[{kind}][5]={{"CreateTexture2D",3,3,39,' in table
    for kind in (5, 7):
        for slot, name in methods.items():
            assert f'[{kind}][{slot}]={{"{name}",' in table
    for slot, name in ((115, "CopySubresourceRegion1"), (116, "UpdateSubresource1")):
        assert f'[7][{slot}]={{"{name}",' in table
    for key, name in ((20, "Buffer"), (38, "Texture1D"), (39, "Texture2D"),
                      (40, "Texture3D"), (45, "Texture2D1"), (46, "Texture3D1")):
        assert f'if(id==__uuidof(ID3D11{name}))return {key};' in native


FIXTURE = r"""
#include <stdint.h>
#include <stddef.h>
#include <time.h>
static volatile uint64_t ticks,mono;
static unsigned reports;
static uint64_t diagnostic_ns(int clock){return ticks;}
uint64_t ori_stage_start(void){return mono;}
void *memset(void *dst,int c,size_t len){
    for(size_t i=0;i<len;i++)((volatile unsigned char*)dst)[i]=c;
    return dst;
}
#define __android_log_print(...) (++reports)
#include "managed/stage_meter.h"
#define CHECK(x) if(!(x))return __LINE__
int test(void){
    CHECK(stage_operation(4,5,0)==ST_CREATE && stage_operation(6,5,0)==ST_CREATE);
    CHECK(stage_operation(7,115,39)==ST_COPY && stage_operation(5,115,39)==ST_COUNT);
    CHECK(stage_operation(5,14,20)==ST_BUFFER && stage_operation(7,15,39)==ST_UNMAP);
    CHECK(stage_operation(5,14,39)==ST_MAP && stage_operation(7,116,45)==ST_UPDATE);
    CHECK(stage_operation(5,47,17)==ST_OTHER && stage_operation(5,29,0)==ST_QUERY);
    CHECK(stage_operation(5,54,0)==ST_MIPS && stage_operation(7,111,0)==ST_FLUSH);
    CHECK(stage_operation(5,12,39)==ST_COUNT);
    ticks=100;
    stage_frame(120,11,1,100);
    CHECK(ori_stage_enabled && !reports);
    ticks=200;ori_stage_handoff(11,0,Y_EVENT);
    ticks=600;ori_stage_handoff(0,5,Y_CRITICAL);
    ticks=610;ori_stage_handoff(5,11,Y_TIMER);
    CHECK(stages.cpu[0]==400 && stages.cpu[1]==100 && stages.cpu[2]==10);
    CHECK(stages.changes[Y_EVENT]==1 && stages.changes[Y_TIMER]==1 && !stages.errors);
    mono=300;ori_stage_call(ST_CREATE,120,0,0,0);
    mono=500;ori_stage_call(ST_MAP,400,7,1,0);
    mono=650;ori_stage_call(ST_MAP,600,7,2,0);
    mono=850;ori_stage_call(ST_UNMAP,800,7,2,0);
    mono=950;ori_stage_call(ST_UNMAP,900,7,1,0);
    CHECK(stages.pairs==2 && stages.mapped==550 && !stages.unpaired);
    CHECK(stages.calls[ST_MAP]==2 && stages.elapsed[ST_MAP]==150 && stages.peak==180);
    mono=1250;ori_stage_call(ST_IDLE,950,0,0,0);
    CHECK(stages.peak==180 && stages.elapsed[ST_IDLE]==300);
    mono=1350;ori_stage_call(ST_MAP,1300,8,1,0x80000001u);
    mono=1400;ori_stage_call(ST_UNMAP,1360,8,1,0);
    CHECK(stages.failed==1 && stages.unpaired==1 && stages.pairs==2);
    ticks=660;stage_frame(121,11,1,1500);
    CHECK(reports==1 && stages.owner==11 && stages.previous==660 && !stages.errors && !stages.failed);
    mono=1550;ori_stage_call(ST_MAP,1560,1,1,0);
    ticks=500;ori_stage_handoff(11,0,Y_OTHER);
    CHECK(stages.errors==2);
    stage_frame(122,0,0,2000);
    CHECK(!ori_stage_enabled && !stages.frame && !stages.errors);
    return 0;
}
"""


def main():
    check_dispatch()
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / "probe"
        subprocess.run([*CC, "-I", ROOT/"android", "-static", "-nostdlib", "-ffreestanding",
                        "-fno-stack-protector", "-Wl,-e,test,--image-base=0x4000000",
                        "-x", "c", "-", "-o", binary], input=FIXTURE, text=True, check=True)
        image = lief.parse(str(binary))
        cpu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        cpu.mem_map(0x4000000, 0x100000)
        for seg in image.segments:
            if seg.type == lief.ELF.Segment.TYPE.LOAD:
                cpu.mem_write(seg.virtual_address, bytes(seg.content))
        stop = 0x40ff000
        cpu.reg_write(UC_ARM64_REG_SP, stop-4096)
        cpu.reg_write(UC_ARM64_REG_LR, stop)
        cpu.emu_start(image.entrypoint, stop, count=300000)
        assert cpu.reg_read(UC_ARM64_REG_PC) == stop
        code = cpu.reg_read(UC_ARM64_REG_X0)
        assert code == 0, f"ARM64 probe check failed at line {code}"
    print("ARM64 stage routing, handoffs, subresources, failure and reset passed")


if __name__ == "__main__":
    main()
