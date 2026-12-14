"""Read the renderer choices compiled into the installed Unity BuildSettings."""
import hashlib, json, sys
from build import LOCAL,OUT
from boot import GAME,SETTINGS,SETTINGS_SHA
sys.path.insert(0,str(LOCAL/"reader"))
import UnityPy
data=(GAME/SETTINGS).read_bytes()
if hashlib.sha256(data).hexdigest()!=SETTINGS_SHA: raise SystemExit("Unexpected settings file")
settings,=[o for o in UnityPy.load(data).objects if o.type.name=="BuildSettings"]
apis=settings.read_typetree()["m_GraphicsAPIs"]
result={"verified_source":SETTINGS,"sha256":SETTINGS_SHA,"m_GraphicsAPIs":apis,
        "graphics_api_names":[{2:"Direct3D11"}.get(a,"unmapped") for a in apis],
        "enum_source":"https://github.com/Unity-Technologies/UnityCsReference/blob/master/Runtime/Export/Graphics/GraphicsEnums.cs"}
(OUT/"coverage/renderer.json").write_text(json.dumps(result,indent=2),encoding="utf8")
print(result["graphics_api_names"])
