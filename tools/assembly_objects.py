"""Build the translated IL2CPP objects with consistent guest arithmetic."""
from boot import B, SRC, FLAGS, BIN
from concurrent.futures import ThreadPoolExecutor
import subprocess

def link(dest, units):
    def compile_one(name):
        src=dest/(name+".c")
        code=name.startswith("code_")
        obj=dest/(name+(".opt.o" if code else ".o"))
        options=["-O2","-fno-strict-aliasing","-fwrapv","-ffp-contract=off"] if code else ["-O0"]
        if not obj.exists() or obj.stat().st_mtime_ns<src.stat().st_mtime_ns:
            subprocess.run([*FLAGS,*options,"-I",SRC,"-c",src,"-o",obj],check=True)
        return obj
    with ThreadPoolExecutor(max_workers=4) as pool:
        objects=list(pool.map(compile_one,units))
    subprocess.run([BIN/"ld.lld.exe","-r","-o",dest/"assembly.new.o",*objects],check=True)
    (dest/"assembly.new.o").replace(dest/"assembly.o")

if __name__=="__main__":
    dest=B/"assembly"
    count=len((dest/"selected.txt").read_text().split())
    link(dest,["tables","pending",*(f"code_{i}" for i in range((count+79)//80))])
    print("ARM64 IL2CPP objects ready:",count)

