"""Run the actual dispatch code on ARM64 with stubbed device feature bits."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import lief
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_SP, UC_ARM64_REG_PC, UC_ARM64_REG_X0
from boot import FLAGS, SRC

HARNESS = r"""
#define ORI_PGO_TRAIN
#include "rcpc_trial.c"
static int mode;
unsigned long getauxval(unsigned long t) {
    return (mode & 4) && t == AT_HWCAP ? HWCAP_LRCPC : 0;
}
char *getenv(const char *key) {
    if(key[4]=='P')return (mode&8) && key[8]=='D'?"1":0;
    if ((mode & 1) && key[9] == 'B') return "1";
    if ((mode & 2) && key[9] == 'P') return "1";
    return 0;
}
int __android_log_print(int prio, const char *tag, const char *fmt, ...) {return 0;}
static unsigned result;
void ori_standard_copy(CPU *c) {result = 0;}
void ori_rcpc_copy(CPU *c) {result = 1;}
static unsigned sample(unsigned frame, int level) {
    result = 2;
    unsigned color = frame == 1899 ? 1299 : frame == 1900 ? 1900 :
                     frame == 7300 ? 1900 : 0;
    ori_trial_frame(frame,level,color);
    F_1611caa80(0);
    return result;
}
unsigned check(int flags) {
    mode = flags;
    unsigned result = 0;
    if(flags&8){
        unsigned frames[]={100,501,601,701,702,801,901,1001,1101,1201,1301,1401,1501,1601,1701,1801,1901,2001};
        unsigned color[]={1,500,600,600,0,800,850,1000,1100,1200,0,1400,1500,1600,1700,1800,1900,2000};
        for(unsigned i=0;i<18;i++){
            ori_trial_frame(frames[i],i==10?8:299,color[i]);
            result|=ori_rcpc_enabled()<<i;
        }
        return result;
    }
    unsigned frames[] = {1,100,1299,1300,1899,1900,3099,3100,6000,6001,6100,7300};
    for (unsigned i=0; i<12; ++i)
        result |= sample(frames[i], i==0 || i==9 ? 8 : 299) << i;
    return result;
}
"""

with TemporaryDirectory() as tmp:
    folder = Path(tmp)
    binary = folder/"gate"
    subprocess.run([*FLAGS,"-I",SRC/"managed","-static","-nostdlib",
                    "-Wl,-e,check","-Wl,--image-base=0x4000000","-x","c","-","-o",binary],
                   input=HARNESS,text=True,check=True)
    elf = lief.parse(str(binary))
    for mode in range(16):
        cpu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        cpu.mem_map(0x4000000,0x200000)
        for seg in elf.segments:
            if seg.type == lief.ELF.Segment.TYPE.LOAD:
                cpu.mem_write(seg.virtual_address,bytes(seg.content))
        cpu.reg_write(UC_ARM64_REG_X0,mode)
        stop = 0x41ffff0
        cpu.reg_write(UC_ARM64_REG_LR,stop)
        cpu.reg_write(UC_ARM64_REG_SP,stop-32)
        cpu.emu_start(elf.get_symbol("check").value,stop,count=20000)
        assert cpu.reg_read(UC_ARM64_REG_PC) == stop
        expected = {5:0x60,6:0x1e0,7:0x60,14:(1<<9)}.get(mode,0)
        actual = cpu.reg_read(UC_ARM64_REG_X0)
        assert actual == expected,(mode,actual,expected)
    print("16 ARM64 combinations passed, including repeated, stale and black samples")
