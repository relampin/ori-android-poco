"""Cross-check JNI exports and frame sampling with synthetic Android callbacks."""
import re,subprocess,tempfile
from pathlib import Path
from build import OUT,LOCAL,BIN,ROOT
import lief
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_LR,UC_ARM64_REG_SP,UC_ARM64_REG_PC,UC_ARM64_REG_X0
from poco_progress import RUNTIME

app=ROOT/"android/managed"
source=(app/"MainActivity.java").read_text(encoding="utf8")
assert RUNTIME in source
prefix="Java_com_poiopro_orinative_MainActivity_"
b=OUT/"managed/apk"
def exports(path):
    out=subprocess.check_output([BIN/"llvm-nm.exe","-D","--defined-only",path],text=True)
    return {row.split()[-1] for row in out.splitlines() if row.strip()}
native=exports(b/"libunityboot.so")
graphics=exports(OUT/"dx-android/trial/libdxandroid.so")
assert {"oriGpuBytes","oriCachedShaderBytes"}<=graphics
names=re.findall(r"static native [^ ]+ (\w+)\(",source)
assert names and {prefix+n for n in names}<=native
print("All",len(names),"JNI entry points and both graphics counters found")
test=r"""
#include "android/managed/surface.c"
unsigned scene_read[SCENE_COUNT],scene_sizes[SCENE_COUNT],graphics_shaders;
const unsigned char *scene_inputs[SCENE_COUNT];
static unsigned hints,fail;
#define BASE 0x100000000ull
int madvise(void *addr,size_t count,int action){
    if(action!=MADV_DONTNEED || (uintptr_t)addr!=BASE+hints*TILE_SIZE || count!=TILE_SIZE)fail++;
    hints++;
    return -1;
}
static int scene_test(void){
    const unsigned char *p=(void*)BASE;
    scene_inputs[5]=p;
    scene_sizes[5]=831248896;
    scene_consumed(5,p-1,1);
    scene_consumed(5,p+scene_sizes[5]-1,2);
    scene_consumed(SCENE_COUNT,p,1);
    for(unsigned i=0;i<16;i++)scene_consumed(5,p+i*TILE_SIZE,500);
    if(hints)return 1;
    scene_consumed(5,p+15*TILE_SIZE+32,8192);
    scene_consumed(5,p+16*TILE_SIZE,2*TILE_SIZE+1);
    if(fail || hints!=3)return 2;
    scene_consumed(5,p+3*TILE_SIZE,1);
    if(hints!=3)return 3;
    // Evict a private metadata tile and then an unmodified one, without discarding its selected mips.
    scene_inputs[8]=p;
    scene_sizes[8]=344592192;
    preserve_scene_tile(8,0);
    for(unsigned i=0;i<=16;i++)scene_consumed(8,p+i*TILE_SIZE,1);
    if(hints!=3)return 4;
    hints=1;
    scene_consumed(8,p,1);
    return !fail && hints==2?0:5;
}
static unsigned waits;
int usleep(unsigned us){waits++;atomic_store(&sample_state,2);return 0;}
int main(){
    graphics_shaders=47736;
    scene_read[1]=0x80000000;scene_read[6]=0x80000001;
    inspect_frame(1);inspect_frame(20);inspect_frame(100);inspect_frame(4260);
    if(waits || atomic_load(&scene_bytes)!=0x100000001ull)return 1;
    if(atomic_load(&progress)!=(((uint64_t)47736<<32)|4260))return 2;
    Java_com_poiopro_orinative_MainActivity_enablePreview(0,0);
    inspect_frame(4247);inspect_frame(4248);inspect_frame(4250);inspect_frame(4252);
    inspect_frame(4260);inspect_frame(4300);inspect_frame(4304);inspect_frame(4308);
    inspect_frame(4320);inspect_frame(4400);inspect_frame(4608);
    if(waits!=7)return 3;
    Java_com_poiopro_orinative_MainActivity_previewDone(0,0,1);
    inspect_frame(4500);
    if(waits!=7 || atomic_load(&sample_state)!=1)return 4;
    return scene_test();
}
"""
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)
    subprocess.run(["javac","--release","8","-encoding","UTF-8","-cp",LOCAL/"android-35/android.jar","-d",path,
        app/"MainActivity.java",app/"StartupDisplay.java",app/"PadState.java",app/"GamePad.java",b/"Inputs.java",ROOT/"tools/SurfaceCheck.java",ROOT/"tools/FadeProbe.java",ROOT/"tools/PadCheck.java"],check=True)
    subprocess.run(["java","-ea","-cp",path,"com.poiopro.orinative.PadCheck"],check=True)
    print("Foreground activity and offscreen reader compiled together")
    exe=path/"fixture"
    subprocess.run([BIN/"clang.exe","--target=aarch64-linux-android28","-O2","-fhosted","-fno-stack-protector",
        "-ffunction-sections","-fdata-sections","-I",ROOT,"-I",b,"-I",OUT/"coverage/unity",
        "-nostdlib","-static","-Wl,--gc-sections,-e,main","-Wl,--image-base=0x4000000","-x","c","-","-o",exe],
        input=test,text=True,check=True)
    elf=lief.parse(str(exe))
    u=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
    u.mem_map(0x4000000,0x100000)
    for seg in elf.segments:
        if seg.type==lief.ELF.Segment.TYPE.LOAD:u.mem_write(seg.virtual_address,bytes(seg.content))
    stop=0x40ff000
    u.reg_write(UC_ARM64_REG_SP,stop-4096)
    u.reg_write(UC_ARM64_REG_LR,stop)
    u.emu_start(elf.entrypoint,stop,count=100000)
    assert u.reg_read(UC_ARM64_REG_PC)==stop
    assert u.reg_read(UC_ARM64_REG_X0)==0
    print("ARM64 counters, scene totals over 4 GiB, transition sampling offscreen and post-color no-wait, mapped scene window passed")
