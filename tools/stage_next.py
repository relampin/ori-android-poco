"""Try extra translations without overwriting the installed release's reference."""
import boot, sys, runpy, shutil
from pathlib import Path
source=boot.B
stage=boot.OUT/"next"
if not (stage/"unity").is_dir():
    (stage/"assembly").mkdir(parents=True,exist_ok=True)
    for file in ["launcher.o","assembly/assembly.o"]:
        shutil.copy2(source/file,stage/file)
    shutil.copytree(source/"unity",stage/"unity")
boot.B=stage
if sys.argv[1:] and sys.argv[1]=="--boot":
    import unity_boot
    unity_boot.test()
else:
    runpy.run_path(str(Path(__file__).with_name("unity_subset.py")),run_name="__main__")
