"""Read hardware capabilities from the authorized Poco without changing its settings."""
from boot import B, CC, SRC
from phone_test import device
import hashlib, json, subprocess, uuid
phone,info=device()
if info["model"]!="2311DRK48I": raise SystemExit("Unexpected phone")
exe=B/"gpu_caps"
subprocess.run([*CC,SRC/"gpu_caps.c","-lvulkan","-o",exe],check=True)
path="/data/local/tmp/ori-caps-"+uuid.uuid4().hex
try:
    phone("push",exe,path)
    if phone("shell","sha256sum",path).split()[0]!=hashlib.sha256(exe.read_bytes()).hexdigest():
        raise SystemExit("Probe transfer failed")
    phone("shell","chmod","700",path)
    caps=dict(line.split("=",1) for line in phone("shell",path).splitlines())
finally:
    phone("shell","rm","-f",path)
requirements=["VK_EXT_depth_clip_enable","VK_KHR_maintenance5","VK_KHR_maintenance6",
              "VK_KHR_load_store_op_none","VK_EXT_robustness2","VK_EXT_transform_feedback"]
missing=[k for k in requirements if k not in caps]
if int(caps["pushBytes"])<256: missing.append("pushConstants >= 256")
for key in ("scalarBlockLayout","descriptorIndexing","shaderInt8","shaderInt16","shaderInt64"):
    if caps[key]!="1": missing.append(key)
print({k:v for k,v in caps.items() if not k.startswith("VK_")})
print("DXVK 3.x unmet checks:",missing)
info.update(caps=caps,missing_dxvk3_checks=missing,source="https://github.com/doitsujin/dxvk/wiki/Driver-support")
(B/"poco-vulkan.json").write_text(json.dumps(info,indent=2),encoding="utf8")
