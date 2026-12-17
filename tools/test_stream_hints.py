"""Exercise the exact read-ahead queue without game files."""
import json
import subprocess
import sys
from build import CC,ROOT,OUT

if __name__=="__main__":
    exe=OUT/"boot/test-stream-hints"
    exe.parent.mkdir(parents=True,exist_ok=True)
    subprocess.run([*CC,ROOT/"tools/test_stream_hints.c","-o",exe],check=True)
    if "--device" in sys.argv:
        from poco_native_jobs import execute
        text,report,_=execute(exe)
        assert "protected=ok shutdown=30" in text
        (exe.parent/"hints-250.json").write_text(json.dumps(dict(report,result=text),indent=2))
        print(text)
