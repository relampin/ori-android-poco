"""Check generated DXVK code and exercise its actual XFB emission with synthetic inputs."""
from pathlib import Path
import subprocess
import tempfile

import mobile_bindings
import mobile_stream0


def check_emission(compiler, module):
    # Execute the generated helpers and SpirvModule emitters at compile time.
    # The recorder counts instruction kinds and skips operand serialization.
    def method(name):
        start = module.index("  void SpirvModule::" + name + "(")
        end = module.index("\n  }", start) + 4
        return module[start:end].replace("void SpirvModule::", "constexpr void ")

    helpers = compiler[compiler.index("  static bool xfbNeedsStreams"):compiler.index("  constexpr uint32_t Icb_")]
    helpers = helpers.replace("  static ", "  static constexpr ")
    return """
using uint32_t = unsigned;
template<class T> using Rc = const T*;
struct Entry { unsigned streamId; };
struct DxbcIsgn {
  Entry outputs[2];
  constexpr auto begin() const { return outputs; }
  constexpr auto end() const { return outputs+2; }
};
struct DxbcXfbInfo { unsigned entryCount; Entry entries[2]; int rasterizedStream; };
namespace spv {
  enum Tokens { CapabilityGeometryStreams, OpDecorate, DecorationStream,
    DecorationXfbBuffer, DecorationXfbStride, DecorationOffset, OpEmitVertex,
    OpEndPrimitive, OpEmitStreamVertex, OpEndStreamPrimitive, Count };
}
struct Recorder {
  unsigned counts[spv::Count]{};
  constexpr void putIns(spv::Tokens op, unsigned) { ++counts[op]; }
  constexpr void putWord(spv::Tokens token) { ++counts[token]; }
  constexpr void putWord(unsigned) {}
  constexpr void putInt32(unsigned) {}
};
struct SpirvModule {
  Recorder m_annotations{}, m_code{};
  bool streams = false;
  constexpr void enableCapability(spv::Tokens) { streams = true; }
  constexpr bool hasCapability(spv::Tokens) { return streams; }
  constexpr unsigned constu32(unsigned id) { return 100 + id; }
""" + method("decorateXfb") + method("opEmitVertex") + method("opEndPrimitive") + """
};
""" + helpers + """
constexpr bool test(unsigned stream, unsigned signature, int raster, bool multi) {
  DxbcXfbInfo xfb{2, {{0},{stream}}, raster};
  DxbcIsgn outputs{{{0},{signature}}};
  SpirvModule module;
  if (xfbNeedsStreams(xfb, &outputs))
    module.enableCapability(spv::CapabilityGeometryStreams);
  for (unsigned i = 0; i < xfb.entryCount; ++i) {
    module.decorateXfb(i, xfb.entries[i].streamId, i, 12, 24);
    auto operand = xfbStreamOperand(module, xfb.entries[i].streamId);
    if (operand != (multi ? 100 + xfb.entries[i].streamId : 0))
      return false;
    module.opEmitVertex(operand);
    module.opEndPrimitive(operand);
  }
  auto a = module.m_annotations.counts;
  auto c = module.m_code.counts;
  return module.streams == multi
      && a[spv::DecorationStream] == 2 * multi
      && a[spv::DecorationXfbBuffer] == 2 && a[spv::DecorationOffset] == 2
      && a[spv::DecorationXfbStride] == 2 && a[spv::OpDecorate] == 6 + 2 * multi
      && c[spv::OpEmitVertex] == 2 * !multi && c[spv::OpEndPrimitive] == 2 * !multi
      && c[spv::OpEmitStreamVertex] == 2 * multi && c[spv::OpEndStreamPrimitive] == 2 * multi;
}
static_assert(test(0, 0, -1, false)); // two output buffers from one stream
static_assert(test(0, 0, 0, false));
static_assert(test(1, 0, -1, true));
static_assert(test(0, 2, -1, true));
static_assert(test(0, 0, 3, true));
"""


def main():
    root = Path(__file__).resolve().parents[1]
    src = root / ".local/dxvk-native/src"
    inc = src.parent / "include"
    clang = root / ".local/android-ndk-r27d/toolchains/llvm/prebuilt/windows-x86_64/bin/clang++.exe"
    flags = ["--target=aarch64-linux-android28", "-std=c++17", "-fsyntax-only", "-fPIC",
             "-DNOMINMAX", "-DDXVK_NATIVE", "-DDXVK_PLATFORM_LINUX", "-DDXVK_WSI_ANDROID",
             "-Wno-ignored-attributes", "-Wno-deprecated-declarations", "-Wno-non-c-typedef-for-linkage"]
    for path in (root / "build/dx-android/gen", root / "android/dx", src, src / "util", inc,
                 inc / "native", inc / "native/windows", inc / "native/directx"):
        flags.extend(["-I", str(path)])
    original = src / "dxbc/dxbc_compiler.cpp"
    spirv = src / "spirv/spirv_module.cpp"
    with tempfile.TemporaryDirectory() as folder:
        gen = Path(folder)
        files = {original, spirv}
        mobile_bindings.instrument(src, gen, files, flags)
        before = (gen / "mobile_dxbc_compiler.cpp").read_text(encoding="utf8")
        raw = spirv.read_text(encoding="utf8")
        for a, b in ((before + " ", raw), (before, raw + " "), (original.read_text(encoding="utf8"), raw)):
            try:
                mobile_stream0.generate(a, b)
            except ValueError:
                continue
            raise AssertionError("Source drift or missing mobile_bindings was accepted")

        mobile_stream0.instrument(src, gen, files, flags)
        paths = (gen / "stream0_dxbc_compiler.cpp", gen / "stream0_spirv_module.cpp")
        assert files == set(paths)
        state = (flags.copy(), [p.stat().st_mtime_ns for p in paths])
        mobile_stream0.instrument(src, gen, files, flags)
        assert files == set(paths) and state == (flags, [p.stat().st_mtime_ns for p in paths])
        assert (gen / "mobile_dxbc_compiler.cpp").read_text(encoding="utf8") == before
        compiler, module = (p.read_text(encoding="utf8") for p in paths)
        assert "scalar.type.ctype == DxbcScalarType::Bool" in compiler
        assert "if (xfbNeedsStreams(*m_moduleInfo.xfb, m_osgn))" in compiler
        assert "m_module.opEmitVertex(xfbStreamOperand(m_module, streamId));" in compiler
        assert "streamVar = xfbStreamOperand(m_module, streamId);" in compiler
        assert "m_module.enableCapability(spv::CapabilityTransformFeedback);" in compiler
        assert "m_module.setExecutionMode(m_entryPointId, spv::ExecutionModeXfb);" in compiler
        fixture = check_emission(compiler, module)
        subprocess.run([clang, *flags, "-x", "c++", "-", *paths], input=fixture.encode(), check=True)
    print("Android ARM64 syntax, stream 0, multiple streams, XFB decorations and idempotence passed.")


if __name__ == "__main__":
    main()
