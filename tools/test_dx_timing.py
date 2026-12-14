"""Check the Android bridge and evaluate synthetic presentation intervals at compile time."""
from pathlib import Path
import subprocess


CHECKS = r"""
#include "dx_guest.cpp"

constexpr bool timingWindows() {
    PresentTiming t;
    uint64_t wall = 9000000000ULL, cpu = 6000000000ULL;
    for (unsigned frame = 1; frame <= 240; ++frame) {
        const bool first = frame <= 120;
        const PresentStamp start{wall + (first ? 80000000 : 16000000), cpu + (first ? 70000000 : 5000000)};
        wall = start.wall + (first ? 12000000 : 1000000);
        cpu = start.cpu + (first ? 2000000 : 100000);
        const unsigned sync = first ? frame % 3 : 1;
        const bool report = t.record(start, {wall, cpu}, sync, true);
        if (report != (frame % 120 == 0) || t.frame != frame) return false;
        if (!report) continue;
        if (t.samples != (first ? 119u : 120u)) return false;
        if (t.meanUs(t.present) != (first ? 12000u : 1000u)) return false;
        if (t.meanUs(t.presentCpu) != (first ? 2000u : 100u)) return false;
        if (t.meanUs(t.outside) != (first ? 80000u : 16000u)) return false;
        if (t.meanUs(t.outsideCpu) != (first ? 70000u : 5000u)) return false;
        if (t.syncMin != (first ? 0u : 1u) || t.syncMax != (first ? 2u : 1u)) return false;
    }
    return true;
}

constexpr bool interruptedIntervals() {
    PresentTiming t;
    t.record({1, 0}, {2, 0}, 0, true);
    if (t.record({3, 1}, {4, 2}, 4, false) || t.frame != 1) return false;
    t.record({10, 5}, {12, 6}, 4, true);
    t.record({11, 7}, {15, 8}, 4, true); // Regressing wall clock
    t.record({16, 8}, {17, 7}, 4, true); // Regressing thread clock
    t.record({}, {}, 4, true); // No clock data
    t.record({18, 9}, {20, 10}, 4, true);
    if (t.samples || t.meanUs(t.present)) return false;
    t.record({2000, 300}, {3500, 525}, 1, true);
    return t.samples == 1 && t.syncMin == 1 && t.syncMax == 1
        && t.outside == 1980 && t.outsideCpu == 290 && t.presentCpu == 225 && t.meanUs(t.present) == 2;
}
static_assert(timingWindows(), "Incorrect presentation averages or window boundaries");
static_assert(interruptedIntervals(), "Invalid intervals reached the timing log");
"""


def main():
    root = Path(__file__).resolve().parents[1]
    bridge = (root / "android/dx_guest.cpp").read_text(encoding="utf8")
    back = bridge.split("static void sampleBackBuffer(", 1)[1].split("static void wide(", 1)[0]
    assert back.index("if(inspect){") < back.index("sc->GetDevice(") < back.index("drainDrawQueries()")
    assert back.index("pass.frame=n+1;") < back.index("if(!inspect)return;") < back.index("sc->GetBuffer(")
    assert "if(passInputEnabled())sampleBoundTarget(" in bridge
    assert "if(passInputEnabled() && pass.detailed())" in bridge
    assert bridge.index("if(a[2]&DXGI_PRESENT_TEST)return") < bridge.index("sampleBackBuffer(sc);")
    dx = root / ".local/dxvk-native"
    inc = dx / "include"
    clang = root / ".local/android-ndk-r27d/toolchains/llvm/prebuilt/windows-x86_64/bin/clang++.exe"
    flags = ["--target=aarch64-linux-android28", "-std=c++17", "-fsyntax-only", "-fPIC",
             "-DNOMINMAX", "-DDXVK_NATIVE", "-DDXVK_PLATFORM_LINUX", "-DDXVK_WSI_ANDROID",
             "-Wno-ignored-attributes", "-Wno-deprecated-declarations", "-Wno-non-c-typedef-for-linkage",
             "-Werror=format"]
    for path in (root / "android", root / "build/dx-android/gen", root / "android/dx", dx / "src",
                 dx / "src/util", inc, inc / "native", inc / "native/windows", inc / "native/directx"):
        flags.extend(["-I", str(path)])
    subprocess.run([clang, *flags, "-x", "c++", "-"], input=CHECKS.encode("utf8"), check=True)
    print("Present timing, inspection guards and Android bridge syntax verified.")


if __name__ == "__main__":
    main()
