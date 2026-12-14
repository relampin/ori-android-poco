"""Instrument the trial DXVK copies only, preserving the existing pipeline counters."""
import hashlib
import re

CONTEXT_SHA = "c4614edda7f4cc4e6e221e9a9ce2f9ef4900ffb412a8333342ff627344a56213"


def replace_once(source, marker, replacement):
    if source.count(marker) != 1:
        raise ValueError("Unexpected DXVK bind-watch insertion point: " + marker)
    return source.replace(marker, replacement)


def generate(graphics, context, headers):
    # mobile_pipelines.instrument has already checked the original graphics source.
    if hashlib.sha256(context.encode("utf8")).hexdigest() != CONTEXT_SHA:
        raise ValueError("Unexpected DXVK descriptor update implementation")
    # The D3D probe is the single source of the opt-in shader allowlist.
    stages = (headers / "stage_probe.h").read_text(encoding="utf8")
    keys = sorted(set(re.findall(r'std::strcmp\(key,\s*"([0-9a-f]{40})"\)', stages)))
    if not 1 <= len(keys) <= 32:
        raise ValueError("Missing or oversized stage probe allowlist")
    rows = ["dxvk::Sha1Digest{" + ",".join(map(str, bytes.fromhex(k))) + "}" for k in keys]
    # Embed the header so changes invalidate the existing object timestamp check.
    watch = (headers / "bind_watch.h").read_text(encoding="utf8")
    watch = replace_once(watch, "/* ORI_STAGE_KEYS */", ",\n    ".join(rows))
    def include(data):
        return replace_once(data, "namespace dxvk {", watch + "\nnamespace dxvk {")

    inputs = "info.undefinedInputs = (providedInputs & consumedInputs) ^ consumedInputs;"
    graphics = replace_once(include(graphics), inputs, inputs + """
    ori_watch::inputs(m_shaders, shader->stage(), info.undefinedInputs);""")
    update = "// Allocate and update descriptor set"
    context = replace_once(include(context), update, """
    if constexpr (BindPoint == VK_PIPELINE_BIND_POINT_GRAPHICS) {
      ori_watch::descriptors(m_state.gp.pipeline->shaders(), *layout, bindMask, m_rc);
    }
    """ + update)
    return graphics, context


def instrument(src, gen, files, headers):
    graphics = gen / "mobile_dxvk_graphics.cpp"
    context = src / "dxvk/dxvk_context.cpp"
    outputs = generate(graphics.read_text(encoding="utf8"), context.read_text(encoding="utf8"), headers)
    for original, name, data in zip((graphics, context), ("graphics", "context"), outputs):
        trial = gen / ("watch_dxvk_" + name + ".cpp")
        if not trial.exists() or trial.read_text(encoding="utf8") != data:
            trial.write_text(data, encoding="utf8")
        files.remove(original)
        files.add(trial)
