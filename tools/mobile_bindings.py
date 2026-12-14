"""Keep a per-pipeline SPIR-V texture condition out of OpConstantComposite."""
import hashlib

SOURCE_SHA="97545d771fa6ed5c07ccea05c1d2e10b4481be71bb7592ac4c8b12c3bb8dbe76"

def generate(source):
    if hashlib.sha256(source.encode("utf8")).hexdigest()!=SOURCE_SHA:
        raise ValueError("Unexpected DXVK texture compiler")
    before="""result.id = m_module.constComposite(
      getVectorTypeId(result.type),
      count, scalarIds.data());"""
    # The boolean comes from OpSpecConstantTrue. Build its vector in the
    # function so every component follows the pipeline's actual binding.
    after="""result.id = scalar.type.ctype == DxbcScalarType::Bool
      ? m_module.opCompositeConstruct(getVectorTypeId(result.type),count,scalarIds.data())
      : m_module.constComposite(getVectorTypeId(result.type),count,scalarIds.data());"""
    if source.count(before)!=1:raise ValueError("Missing vector helper")
    return source.replace(before,after)

def instrument(src,gen,files,flags):
    original=src/"dxbc/dxbc_compiler.cpp"
    trial=gen/"mobile_dxbc_compiler.cpp"
    data=generate(original.read_text(encoding="utf8"))
    if not trial.exists() or trial.read_text(encoding="utf8")!=data:
        trial.write_text(data,encoding="utf8")
    files.remove(original)
    files.add(trial)
    flags.extend(["-I",str(original.parent)])
