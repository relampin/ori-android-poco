"""Remove only our recorded, temporary phone test files after a USB disconnect."""
from pathlib import Path
from build import OUT
import re,subprocess
record=OUT/"coverage"/"pending-probe.txt"
def recover(phone):
    if not record.exists(): return
    folder=record.read_text(encoding="ascii").strip()
    if not re.fullmatch("/data/local/tmp/ori-live-[a-f0-9]{32}",folder):
        raise RuntimeError("Invalid recorded probe folder")
    if phone("shell","if [ -d "+folder+" ]; then echo present; fi")=="present":
        from guest_inputs import FILES
        phone("shell","rm","-f",*(folder+"/"+f for f in ("libunits.so","probe-hot","globalgamemanagers","libdxandroid.so",*FILES)))
        phone("shell","rmdir",folder)
    record.unlink()
