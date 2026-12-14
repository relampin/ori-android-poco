"""Exercise the generated DXVK surface owner against a simulated Vulkan driver on ARM64."""
import subprocess, tempfile
from pathlib import Path
import lief
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_PC, UC_ARM64_REG_SP, UC_ARM64_REG_LR
from build import BIN, OUT

src=(OUT/"dx-android/gen/vulkan_android_presenter.cpp").read_text(encoding="utf8")
create=src[src.index("  VkResult Presenter::createSurface()"):src.index("  void Presenter::destroySwapchain()")]
destroy=src[src.index("  void Presenter::destroySurface()"):src.rindex("\n}")]
stub=r"""
using VkSurfaceKHR=unsigned;
using VkResult=int;
using VkBool32=unsigned;
enum {VK_NULL_HANDLE=0,VK_SUCCESS=0,VK_FALSE=0,VK_ERROR_OUT_OF_HOST_MEMORY=-1};
struct Driver {
    int test;
    unsigned releases,invalid;
    int instance(){return 11;}
    void vkDestroySurfaceKHR(int i,unsigned surface,void*){
        invalid+=(i!=11 || surface!=99);
        ++releases;
    }
    int vkGetPhysicalDeviceSurfaceSupportKHR(int,int,unsigned surface,unsigned* support){
        *support=test!=2;
        return test==1 ? -2 : 0;
    }
};
namespace wsi {
    int createSurface(int,Driver *d,unsigned *out){
        *out=d->test==3?123:99; // output is undefined if creation fails
        return d->test==3?-3:0;
    }
}
struct Presenter {
    Driver* m_vki;
    unsigned m_surface=0;
    int m_window=0;
    struct {int adapter,queueFamily;} m_device={};
    VkResult createSurface();
    void destroySurface();
};
"""
check=r"""
extern "C" unsigned check(unsigned n) {
    Driver d{int(n)};
    Presenter p{&d};
    p.destroySurface();
    int r=p.createSurface();
    if ((r==0)!=(n==0)) return 1;
    if (p.m_surface!=(n==0?99:0)) return 2;
    p.destroySurface();
    p.destroySurface();
    if (p.m_surface || d.invalid || d.releases!=(n==3?0:1)) return 3;
    d.test=0;
    if (p.createSurface()!=0) return 4;
    p.destroySurface();
    return d.invalid || d.releases!=(n==3?1:2) ? 5:0;
}
"""
with tempfile.TemporaryDirectory() as folder:
    exe=Path(folder)/"presenter"
    subprocess.run([BIN/"clang++.exe","--target=aarch64-linux-android28","-std=c++17","-O0",
        "-fno-stack-protector","-static","-nostdlib","-Wl,-e,check,--image-base=0x4000000",
        "-x","c++","-","-o",exe],input=stub+create+destroy+check,text=True,check=True)
    elf=lief.parse(str(exe))
    cpu=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
    cpu.mem_map(0x4000000,0x100000)
    for seg in elf.segments:
        if seg.type==lief.ELF.Segment.TYPE.LOAD:cpu.mem_write(seg.virtual_address,bytes(seg.content))
    stop=0x40ff000
    for case in range(4):
        for reg,val in ((UC_ARM64_REG_X0,case),(UC_ARM64_REG_SP,stop-4096),(UC_ARM64_REG_LR,stop)):cpu.reg_write(reg,val)
        cpu.emu_start(elf.entrypoint,stop,count=3000)
        assert cpu.reg_read(UC_ARM64_REG_PC)==stop
        assert cpu.reg_read(UC_ARM64_REG_X0)==0,(case,cpu.reg_read(UC_ARM64_REG_X0))
print("ARM64 presenter passed creation, unsupported queue, failed support query, lost surface, repeated destruction and recovery")
