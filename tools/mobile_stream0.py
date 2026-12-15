"""Use ordinary geometry emission for single-stream transform feedback on Android."""
import hashlib


# The compiler input already includes mobile_bindings' boolean-vector fix.
COMPILER_SHA = "a2199f72255aa62d9e6704bb1f4f3cdcfa894f455c19249f9c60814728a0369c"
MODULE_SHA = "8b7d17c6be128073dac7af035a519b863aae6a2c4fc3cbff97411ba96251b2f0"

HELPERS = """
  static bool xfbNeedsStreams(const DxbcXfbInfo& xfb, const Rc<DxbcIsgn>& outputs) {
    if (xfb.rasterizedStream > 0)
      return true;
    for (uint32_t i = 0; i < xfb.entryCount; i++)
      if (xfb.entries[i].streamId != 0)
        return true;
    if (outputs != nullptr)
      for (auto e = outputs->begin(); e != outputs->end(); ++e)
        if (e->streamId != 0)
          return true;
    return false;
  }

  // An operand of zero selects OpEmitVertex / OpEndPrimitive in SpirvModule.
  // constu32(0) instead returns a nonzero SPIR-V ID for an explicit stream.
  static uint32_t xfbStreamOperand(SpirvModule& module, uint32_t stream) {
    if (stream != 0)
      module.enableCapability(spv::CapabilityGeometryStreams);
    return module.hasCapability(spv::CapabilityGeometryStreams) ? module.constu32(stream) : 0;
  }
"""


def replace_once(source, marker, replacement):
    if source.count(marker) != 1:
        raise ValueError("Unexpected DXVK XFB insertion point: " + marker)
    return source.replace(marker, replacement)


def generate(compiler, module):
    for code, expected, name in ((compiler, COMPILER_SHA, "mobile_dxbc_compiler.cpp"),
                                 (module, MODULE_SHA, "spirv_module.cpp")):
        if hashlib.sha256(code.encode("utf8")).hexdigest() != expected:
            raise ValueError("Unexpected DXVK XFB source: " + name)

    compiler = replace_once(compiler, "namespace dxvk {", "namespace dxvk {\n" + HELPERS)
    compiler = replace_once(compiler, "      m_module.enableCapability(spv::CapabilityGeometryStreams);",
                            """      if (xfbNeedsStreams(*m_moduleInfo.xfb, m_osgn))
        m_module.enableCapability(spv::CapabilityGeometryStreams);""")
    # Unity can request an implicit GS for a vertex shader or supply a real GS.
    compiler = replace_once(compiler, "m_module.opEmitVertex(m_module.constu32(streamId));",
                            "m_module.opEmitVertex(xfbStreamOperand(m_module, streamId));")
    compiler = replace_once(compiler, "streamVar = m_module.constu32(streamId);",
                            "streamVar = xfbStreamOperand(m_module, streamId);")
    decoration = """    m_annotations.putIns  (spv::OpDecorate, 4);
    m_annotations.putWord (object);
    m_annotations.putWord (spv::DecorationStream);
    m_annotations.putInt32(streamId);"""
    module = replace_once(module, decoration,
                          "    if (hasCapability(spv::CapabilityGeometryStreams)) {\n"
                          + "\n".join("  " + line for line in decoration.splitlines()) + "\n    }")
    return compiler, module


def instrument(src, gen, files, flags):
    inputs = (gen / "mobile_dxbc_compiler.cpp", src / "spirv/spirv_module.cpp")
    trials = (gen / "stream0_dxbc_compiler.cpp", gen / "stream0_spirv_module.cpp")
    if any((original in files) == (trial in files) for original, trial in zip(inputs, trials)):
        raise ValueError("Run mobile_stream0 after mobile_bindings")
    outputs = generate(*(path.read_text(encoding="utf8") for path in inputs))
    for original, trial, data in zip(inputs, trials, outputs):
        if not trial.exists() or trial.read_text(encoding="utf8") != data:
            trial.write_text(data, encoding="utf8")
        files.discard(original)
        files.add(trial)
    if str(inputs[1].parent) not in flags:
        flags.extend(["-I", str(inputs[1].parent)])
