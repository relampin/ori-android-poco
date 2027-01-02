"""Exercise the opt-in 307 presentation policy on AArch64, without ADB."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import lief
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_SP, UC_ARM64_REG_PC, UC_ARM64_REG_X0
from boot import FLAGS, SRC

PROGRAM = r"""
#include "startup_present.h"
#define CHECK(test) do { if (!(test)) return __LINE__; } while (0)
int check(void) {
    StartupPresent s = {0};
    CHECK(!startup_probe(&s,-1,0,0,0,0,0,0));
    CHECK(!startup_probe(&s,307,1,0,5000,0,0,0));
    CHECK(!startup_probe(&s,307,2,1,5000,0,0,0));
    CHECK(startup_probe(&s,307,3,1,5012,0,0,0));
    CHECK(!startup_probe(&s,307,3,1,5024,0,0,0));
    CHECK(!startup_probe(&s,307,4,1,5024,0,0,0));
    CHECK(!startup_probe(&s,307,5,1,5030,0,1,0));
    CHECK(!startup_probe(&s,307,6,1,5040,0,0,1));
    CHECK(!startup_probe(&s,307,7,1,5050,0,0,2));
    CHECK(!startup_probe(&s,307,130,1,5060,0,0,0));
    CHECK(!startup_probe(&s,307,131,132,5070,0,0,0));
    CHECK(startup_probe(&s,307,132,132,5080,0,0,0));
    CHECK(!startup_probe(&s,307,132,132,5090,0,0,0));
    CHECK(!startup_probe(&s,305,133,132,5100,0,0,0));
    CHECK(!startup_probe(&s,307,134,133,5110,0,0,0));
    CHECK(s.done && s.probes==2);
    StartupPresent t={0};
    unsigned shown=1;
    for(unsigned i=0;i<4000;i++){
        int p=startup_probe(&t,307,shown,shown,5000+10*i,0,0,0);
        CHECK(p==(i&1));
        shown+=!p;
    }
    CHECK(shown==2001 && t.probes==2000);
    CHECK(!startup_probe(&t,307,shown,shown,46000,1,0,0));
    CHECK(!startup_probe(&t,307,shown+1,shown,46010,0,0,0));
    CHECK(!startup_probe(&t,299,shown+2,shown,46020,0,0,0));
    return 0;
}
"""

def main():
    with TemporaryDirectory() as directory:
        path=Path(directory)/"check"
        subprocess.run([*FLAGS,"-I",SRC/"managed","-mno-outline-atomics","-static","-nostdlib",
                        "-Wl,-e,check","-Wl,--image-base=0x4000000","-x","c","-","-o",path],
                       input=PROGRAM,text=True,check=True)
        elf=lief.parse(str(path))
        cpu=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
        cpu.mem_map(0x4000000,0x200000)
        for segment in elf.segments:
            if segment.type==lief.ELF.Segment.TYPE.LOAD:
                cpu.mem_write(segment.virtual_address,bytes(segment.content))
        stop=0x41ffff0
        cpu.reg_write(UC_ARM64_REG_LR,stop)
        cpu.reg_write(UC_ARM64_REG_SP,stop-32)
        cpu.emu_start(elf.get_symbol("check").value,stop,count=1000000)
        assert cpu.reg_read(UC_ARM64_REG_PC)==stop
        line=cpu.reg_read(UC_ARM64_REG_X0)
        assert not line, f"Failed ARM64 check on C line {line}"
        print("Startup presentation checks passed on ARM64, including 4000 loading frames")

if __name__=="__main__":
    main()
