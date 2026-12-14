"""Check generated probes in memory. No object files or game data are needed."""
from pathlib import Path
import subprocess

import dx_bind_watch
import mobile_pipelines


def main():
    base = Path(__file__).resolve().parents[1]
    dx = base / ".local/dxvk-native"
    src = dx / "src"
    inc = dx / "include"
    headers = base / "android/dx"
    graphics = mobile_pipelines.graphics((src / "dxvk/dxvk_graphics.cpp").read_text(encoding="utf8"))
    context = (src / "dxvk/dxvk_context.cpp").read_text(encoding="utf8")
    g, c = dx_bind_watch.generate(graphics, context, headers)
    assert g.count("oriPipelineStats(") == g.count("ori_watch::inputs(") == 1
    assert g.index("info.undefinedInputs =") < g.index("ori_watch::inputs(") < g.index("return shader->createShaderModule")
    assert c.count("ori_watch::descriptors(") == 1
    assert c.index("bindMask.setFirst(") < c.index("ori_watch::descriptors(") < c.index("m_cmd->updateDescriptorSetWithTemplate(set,")
    assert "if constexpr (BindPoint == VK_PIPELINE_BIND_POINT_GRAPHICS)" in c
    assert "binding.type == VK_DESCRIPTOR_TYPE_SAMPLER" in c and "&& !dummySampler" in c
    for source in (g, c):
        assert 'std::getenv("ORI_PASS_INPUTS")' in source and "if (count == 64)" in source
        assert "/* ORI_STAGE_KEYS */" not in source
        assert "dxvk::Sha1Digest{0,42,169,62," in source
    for bad_g, bad_c in ((graphics, context + " "), (graphics + graphics, context)):
        try:
            dx_bind_watch.generate(bad_g, bad_c, headers)
        except ValueError:
            continue
        raise AssertionError("Source drift not rejected")
    clang = base / ".local/android-ndk-r27d/toolchains/llvm/prebuilt/windows-x86_64/bin/clang++.exe"
    flags = ["--target=aarch64-linux-android28", "-std=c++17", "-fsyntax-only", "-fPIC",
             "-DNOMINMAX", "-DDXVK_NATIVE", "-DDXVK_PLATFORM_LINUX", "-DDXVK_WSI_ANDROID",
             "-Wno-ignored-attributes", "-Wno-deprecated-declarations", "-Wno-non-c-typedef-for-linkage"]
    for path in (base / "build/dx-android/gen", headers, src, src / "util", inc, inc / "native",
                 inc / "native/windows", inc / "native/directx", src / "dxvk"):
        flags.extend(["-I", str(path)])
    for source in (g, c):
        subprocess.run([clang, *flags, "-x", "c++", "-"], input=source.encode("utf8"), check=True)
    print("DXVK VS/PS and descriptor probes verified. Generation and Android syntax checks passed.")


if __name__ == "__main__":
    main()
