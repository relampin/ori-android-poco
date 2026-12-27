"""Build an isolated DXVK trial from a verified local APK."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED


def stage_updates(source):
    # Pinned after bind_watch instrumentation. Keep DXVK's existing staging
    # allocation, tracking of both resources and all barriers unchanged.
    if hashlib.sha256(source.encode()).hexdigest() != "20e81401bc12317e2ec7162bde984da109a7befde34546b85fb607f9d35bd558":
        raise ValueError("Review the updateBuffer branches before running this trial")
    needle = "if ((size <= 4096) && ((size & 0x3) == 0) && ((offset & 0x3) == 0)) {"
    if source.count(needle) != 1:
        raise ValueError("Unexpected inline update path")
    replace = """const bool small = (size <= 4096) && !(size & 3) && !(offset & 3);
    static const bool stage = [] {
      const char* mode = std::getenv("ORI_RESOURCES");
      return mode && !std::strcmp(mode, "base");
    }();
    if (small && stage) {
      static const int notice = __android_log_print(ANDROID_LOG_INFO, "OriNative",
        "StagedUpdates enabled=1 limit=4096");
      (void)notice;
    }
    if (small && !stage) {"""
    return "#include <cstdlib>\n#include <android/log.h>\n" + source.replace(needle, replace)


def main():
    from build import OUT, LOCAL
    from test_managed import digest, sha
    tools = LOCAL/"android-15"
    sign = ["java", "-jar", tools/"lib/apksigner.jar"]
    root = OUT/"dx-android"
    compact = "--compact-pool" in sys.argv
    version = "0.20.55" if compact else "0.20.53"
    target = root/("compact-pool" if compact else "stage-updates")
    def objects(which):
        return (root/which/"objects.rsp").read_text().splitlines()
    base = objects("stage-updates" if compact else "render-lanes")
    variant = objects(target.name)
    old, new = (("gen_dxvk_mobile_pool.", "gen_dxvk_mobile_pool8.") if compact else
                ("gen_watch_dxvk_context.", "gen_staged_dxvk_context."))
    replaced = [p.replace(old,new) for p in base]
    if sum(old in p for p in base) != 1 or sorted(replaced) != sorted(variant) or (compact and replaced != variant):
        raise ValueError("Other DXVK units changed")
    ref = OUT/f"Ori-Diagnostico-{version}.apk"
    trial = target/ref.name
    dx = target/"libdxandroid.so"
    expected = ("cb0c561a678de8d33a23e57f540916827eb760d9211a1c109035f197f9adfad0" if compact else
                "71b5069a00d633256cdeab0bc1341f887765bb2af647edc39d91b4d41bcd83fa")
    if digest(ref) != expected:
        raise ValueError(f"Expected the verified {version} APK")
    if b"StagedUpdates enabled=1" not in dx.read_bytes():
        raise ValueError("Missing transfer trial")
    def files(z):
        return sorted(n for n in z.namelist() if not n.startswith("META-INF/"))
    def signer(apk):
        output = subprocess.check_output([*sign, "verify", "--print-certs", apk], text=True)
        return next(s for s in output.splitlines() if "certificate SHA-256 digest:" in s)
    library = "lib/arm64-v8a/libdxandroid.so"
    with TemporaryDirectory(dir=target) as tmp, ZipFile(ref) as orig:
        raw, aligned = Path(tmp)/"base.apk", Path(tmp)/"aligned.apk"
        with ZipFile(raw, "w", ZIP_DEFLATED, compresslevel=1) as z:
            for name in files(orig):
                if name == library:
                    z.write(dx, name)
                elif orig.getinfo(name).compress_type == ZIP_STORED:
                    z.writestr(name, orig.read(name), compress_type=ZIP_STORED)
                else:
                    with orig.open(name) as src, z.open(name, "w") as dst:
                        shutil.copyfileobj(src, dst, 1024*1024)
        subprocess.run([tools/"zipalign.exe", "-f", "-P", "16", "4", raw, aligned], check=True)
        subprocess.run([tools/"zipalign.exe", "-c", "-P", "16", "4", aligned], check=True)
        subprocess.run([*sign, "sign", "--ks", LOCAL/"ori-test.jks", "--ks-pass",
                        "file:"+str(LOCAL/"ori-test.secret"), "--out", trial, aligned], check=True)
        if signer(ref) != signer(trial):
            raise ValueError("Signer mismatch")
        with ZipFile(trial) as z:
            if files(z) != files(orig):
                raise ValueError("APK contents differ")
            for name in files(orig):
                if z.getinfo(name).compress_type != orig.getinfo(name).compress_type:
                    raise ValueError("Compression changed for " + name)
                with orig.open(name) as a, z.open(name) as b:
                    if sha(b) != (digest(dx) if name == library else sha(a)):
                        raise ValueError("Unexpected APK entry " + name)
    want = digest(trial)
    print("Verified", want, flush=True)
    if "--install" not in sys.argv:
        return
    from phone_test import device
    phone, info = device()
    package = "com.poiopro.orinative"
    def installed():
        path = phone("shell", "pm", "path", package).removeprefix("package:")
        return path.startswith("/") and phone("shell", "sha256sum", path).split()[0]
    if info["model"] != "2311DRK48I" or installed() != digest(ref):
        raise ValueError(f"Expected the unchanged {version} control on POCO X6 Pro")
    if phone("shell", "pidof "+package+" || true"):
        raise ValueError("Active session")
    try:
        status = phone("install", "--no-incremental", "-r", trial)
    except subprocess.CalledProcessError as e:
        raise SystemExit(e.stdout + e.stderr) from e
    if "Success" not in status or installed() != want:
        raise ValueError("Installation not verified")
    receipt = dict(installed_verified=True, apk_sha256=want, base_sha256=digest(ref),
                   dx_sha256=digest(dx), version=version, package=package)
    if compact:
        receipt["pool_trial_mib"] = 8
    (target/"install.json").write_text(json.dumps(receipt, indent=2), encoding="utf8")
    print(receipt)


if __name__ == "__main__":
    main()
