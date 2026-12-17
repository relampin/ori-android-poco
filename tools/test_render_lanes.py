"""Compile the isolated DXVK scheduling test. Use --device for the POCO."""
import json
import subprocess
import sys
from build import CC, ROOT, OUT

if __name__=="__main__":
    exe=OUT/"boot/test-render-lanes"
    exe.parent.mkdir(exist_ok=True,parents=True)
    subprocess.run([*CC,ROOT/"tools/test_render_lanes.c","-o",exe],check=True)
    if "--device" in sys.argv:
        from poco_native_jobs import execute
        out,report,_=execute(exe)
        print(out,report)
        assert "restore=ok" in out
        (exe.parent/"lanes249-test.json").write_text(json.dumps(dict(report,result=out),indent=2))
