from boot import B, SRC, CC, compile_core
import subprocess

def link():
    common = [*CC, "-Wl,-z,max-page-size=16384", "-Wl,--no-undefined", "-Wl,-Bsymbolic",
              B/"boot.o", B/"launcher.o", SRC/"host.c", "-lvulkan"]
    subprocess.run([*common, "-DBOOT_CLI", "-o", B/"arm64-boot"], check=True)
    subprocess.run([*common, "-shared","-Wl,-soname,libboot.so","-o", B/"libboot.so"], check=True)

if __name__=="__main__":
    compile_core()
    link()
