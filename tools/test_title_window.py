"""Exercise title window ownership with simulated ANativeWindows on AArch64."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import lief
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_PC, UC_ARM64_REG_SP, UC_ARM64_REG_X0

from build import BIN, ROOT

TEST = r"""
#include "title_window.cpp"
struct ANativeWindow { int w, h, references; };
extern "C" int32_t ANativeWindow_getWidth(ANativeWindow* w){return w->w;}
extern "C" int32_t ANativeWindow_getHeight(ANativeWindow* w){return w->h;}
extern "C" void ANativeWindow_acquire(ANativeWindow* w){++w->references;}
extern "C" void ANativeWindow_release(ANativeWindow* w){--w->references;}
#define VERIFY(x) do { if (!(x)) return __LINE__; } while (0)
extern "C" int check(){
    ANativeWindow old{1920,1080,1}, low{1280,720,1}, next{1920,1080,1}, other{1920,1080,1};
    VERIFY(ori_active_window(&old)==&old);
    VERIFY(!ori_resume_window(nullptr,&next));
    VERIFY(!ori_resume_window(&old,nullptr));
    VERIFY(!ori_resume_window(&old,&old));
    VERIFY(!ori_resume_window(&old,&low));
    VERIFY(ori_resume_window(&old,&next));
    VERIFY(next.references==2 && old.references==1 && low.references==1);
    VERIFY(!ori_resume_window(&old,&other));
    VERIFY(ori_active_window(&old)==&next && ori_active_window(&next)==&next);
    VERIFY(ori_active_window(&other)==&other && !ori_active_window(nullptr));
    ori_release_window();
    ori_release_window();
    VERIFY(next.references==1 && old.references==1 && other.references==1);
    VERIFY(ori_active_window(&old)==&old);
    VERIFY(ori_resume_window(&other,&next));
    VERIFY(ori_active_window(&other)==&next && ori_active_window(&old)==&old);
    ori_release_window();
    VERIFY(next.references==1);
    return 0;
}
"""


def main():
    with TemporaryDirectory() as tmp:
        exe = Path(tmp)/"title"
        subprocess.run([BIN/"clang++.exe", "--target=aarch64-linux-android28", "-std=c++17",
                        "-O2", "-fno-stack-protector", "-mno-outline-atomics", "-nostdlib",
                        "-static", "-Wl,-e,check", "-Wl,--image-base=0x4000000",
                        "-I", ROOT/"android/dx", "-x", "c++", "-", "-o", exe],
                       input=TEST, text=True, check=True)
        elf = lief.parse(str(exe))
        cpu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        cpu.mem_map(0x4000000, 0x200000)
        for segment in elf.segments:
            if segment.type == lief.ELF.Segment.TYPE.LOAD:
                cpu.mem_write(segment.virtual_address, bytes(segment.content))
        end = 0x41ffff0
        cpu.reg_write(UC_ARM64_REG_LR, end)
        cpu.reg_write(UC_ARM64_REG_SP, end-32)
        cpu.emu_start(elf.get_symbol("check").value, end, count=100000)
        assert cpu.reg_read(UC_ARM64_REG_PC) == end
        line = cpu.reg_read(UC_ARM64_REG_X0)
        assert not line, f"Title window check failed at line {line}"
        print("ARM64 title window checks passed for identity, rejection, transfer and teardown")


if __name__ == "__main__":
    main()
