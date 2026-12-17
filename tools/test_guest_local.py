"""Build the two-thread test of the actual Windows guest APIs on ARM64."""
import json
import subprocess
import sys
from build import CC,ROOT,OUT

if __name__=="__main__":
    binary=OUT/"boot/test-guest-local"
    binary.parent.mkdir(parents=True,exist_ok=True)
    subprocess.run([*CC,"-DLOAD_UNITY","-DPOCO_SCENE","-Wl,--gc-sections","-I",ROOT,
                    "-I",OUT/"coverage/unity","-I",OUT/"dx-android/gen",
                    ROOT/"tools/test_guest_local.c","-o",binary],check=True)
    if "--device" in sys.argv:
        from poco_native_jobs import execute
        text,report,_=execute(binary)
        assert "checks=131072 recycle=ok" in text
        (binary.parent/"guest-local-250.json").write_text(json.dumps(dict(report,result=text),indent=2))
        print(text)
