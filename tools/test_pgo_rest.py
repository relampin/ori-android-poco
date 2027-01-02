"""Exercise the title-only rest on ARM64 without waiting or using a live device."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import lief
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_SP, UC_ARM64_REG_PC, UC_ARM64_REG_X0
from boot import FLAGS, SRC

surface=(SRC/"managed/surface.c").read_text()
code=surface[surface.index("static _Atomic int title_rest;"):surface.index("#endif\nvoid inspect_frame")]
test=r"""
#include <jni.h>
#include <stdatomic.h>
#include <time.h>
#include <android/log.h>
static int flags;
static unsigned slept;
static char *setting(const char *key){
    if(key[4]=='F')return (flags&16)?"1":0;
    if(key[8]=='S')return (flags&64)?"1":0;
    if(key[8]=='D')return (flags&2)?"1":0;
    if(key[9]=='O' && key[10]=='M')return (flags&4)?"1":0;
    return (flags&1)?"1":0;
}
#define getenv setting
#define nanosleep pretend_sleep
#define __android_log_print(...) ((void)0)
static int pretend_sleep(const struct timespec *,struct timespec *);
"""+code+r"""
#define resume(v) Java_com_poiopro_orinative_MainActivity_resumePgoTitle(0,0,v)
#define waiting() Java_com_poiopro_orinative_MainActivity_pgoTitleWaiting(0,0)
static int pretend_sleep(const struct timespec *tick,struct timespec *unused){
    slept++;
    if(!waiting() || tick->tv_sec || tick->tv_nsec!=250000000) slept+=10000;
    if(slept==1)resume(-1);
    if(slept==2)resume(390);
    if(slept==3 && !(flags&8))resume(389);
    if(slept==3000 && (flags&32))resume(389);
    if(slept==6000 && (flags&64))resume(389);
    return 0;
}
int check(int mode){
    flags=mode;
    resume(389);
    cool_title(500,500);
    cool_title(599,580);
    cool_title(600,0);
    cool_title(650,520);
    cool_title(651,652);
    if(slept || waiting())return -1;
    cool_title(701,700);
    cool_title(901,900);
    return waiting() ? -2 : slept;
}
"""
with TemporaryDirectory() as tmp:
    binary=Path(tmp)/"rest"
    subprocess.run([*FLAGS,"-mno-outline-atomics","-static","-nostdlib","-Wl,-e,check",
                    "-Wl,--image-base=0x4000000","-x","c","-","-o",binary],
                   input=test,text=True,check=True)
    elf=lief.parse(str(binary))
    for mode in range(128):
        cpu=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
        cpu.mem_map(0x4000000,0x200000)
        for segment in elf.segments:
            if segment.type==lief.ELF.Segment.TYPE.LOAD:
                cpu.mem_write(segment.virtual_address,bytes(segment.content))
        stop=0x41ffff0
        cpu.reg_write(UC_ARM64_REG_X0,mode)
        cpu.reg_write(UC_ARM64_REG_LR,stop)
        cpu.reg_write(UC_ARM64_REG_SP,stop-32)
        cpu.emu_start(elf.get_symbol("check").value,stop,count=500000)
        assert cpu.reg_read(UC_ARM64_REG_PC)==stop
        actual=cpu.reg_read(UC_ARM64_REG_X0)
        fullhd_pair = bool(mode&4 and mode&16)
        timeout = (3000 if mode&32 else (6000 if mode&64 else 5760)) if fullhd_pair else 2880
        expected=(timeout if mode&8 else 3) if mode&1 and mode&6 else 0
        assert actual==expected,(mode,actual,expected)
    print("128 ARM64 title cooldown cases passed, including opt-in, screen rest, late resume and timeout")
