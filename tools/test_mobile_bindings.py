"""Keep DXVK's boolean binding flags dynamic in Android texture instructions."""
from pathlib import Path
from mobile_bindings import generate

source=Path(__file__).resolve().parents[1]/".local/dxvk-native/src/dxbc/dxbc_compiler.cpp"
original=source.read_text(encoding="utf8")
patched=generate(original)
assert patched.count("bound.id = texture.specId;")==3
assert patched.count("emitBuildVector(bound, result.type.ccount)")==3
assert patched.count("m_module.opCompositeConstruct(")==original.count("m_module.opCompositeConstruct(")+1
assert "scalar.type.ctype == DxbcScalarType::Bool" in patched
for changed in (original+" ",patched):
    try:generate(changed)
    except ValueError:pass
    else:raise AssertionError("Unexpected source accepted")
print("Three texture checks preserved. Only the boolean vector construction changed.")
