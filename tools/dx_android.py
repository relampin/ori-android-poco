"""Cross-compile the pinned DXVK Native sources with the Android NDK."""
from build import ROOT,LOCAL,OUT,BIN
from concurrent.futures import ThreadPoolExecutor
import subprocess,re,struct,sys,hashlib
from pathlib import Path
repo=LOCAL/"dxvk-native"
build=OUT/"dx-android"
compact="--compact-pool" in sys.argv
resume="--title-window" in sys.argv
if resume and not compact:
    raise SystemExit("Title window requires the compact pool")
if compact and "--stage-updates" not in sys.argv:
    raise SystemExit("Compact pool requires the staged DXVK trial")
build.mkdir(exist_ok=True,parents=True)
pin="c8dc91fabd00cac11d697ccf07426e798393cd40"
if subprocess.check_output(["git","-C",repo,"rev-parse","HEAD"],text=True).strip()!=pin:
    raise SystemExit("DXVK Native revision mismatch")
import prepare_dx, dx_methods
src=repo/"src"
inc=repo/"include"
gen=build/"gen"
gen.mkdir(exist_ok=True)
(gen/"version.h").write_text('#define DXVK_VERSION "native-1.9.2b Android"\n')
flags=["--target=aarch64-linux-android28","-fPIC","-O1","-ffunction-sections","-fdata-sections","-DNOMINMAX","-DDXVK_NATIVE","-DDXVK_PLATFORM_LINUX","-DDXVK_WSI_ANDROID",
       "-Wno-ignored-attributes","-Wno-deprecated-declarations","-Wno-non-c-typedef-for-linkage","-Wno-missing-braces","-Wno-unused-command-line-argument"]
for d in (gen,ROOT/"android"/"dx",src,src/"util",inc,inc/"native",inc/"native/windows",inc/"native/directx"):
    flags.extend(["-I",str(d)])
def obj(p): return build/("_".join(p.relative_to(repo if repo in p.parents else ROOT).parts)+".o")
def compile_one(p):
    o=obj(p)
    headers={"dx_guest.cpp":["render_probe.h","pass_inputs.h","full_color.h","actor_probe.h"],
             "pixel_probe.cpp":["stage_probe.h","blur_probe.h"]}
    deps=[ROOT/"android/dx"/h for h in headers.get(p.name,[])]
    if p.name=="dx_guest.cpp":deps.append(gen/"dx_forward.inc")
    if o.exists() and any(o.stat().st_mtime_ns<h.stat().st_mtime_ns for h in deps):o.unlink()
    if o.is_file() and o.stat().st_mtime_ns>max(p.stat().st_mtime_ns,(ROOT/"android"/"dx"/"x86intrin.h").stat().st_mtime_ns): return True
    compiler=[BIN/"clang.exe"] if p.suffix==".c" else [BIN/"clang++.exe","-std=c++17"]
    r=subprocess.run([*compiler,*flags,"-c",p,"-o",o],capture_output=True,text=True,errors="replace")
    if r.returncode:
        (build/(o.name+".err")).write_text(r.stderr,encoding="utf8")
        print("ERROR",p.name,next((s.split("error: ")[-1] for s in r.stderr.splitlines() if "error:" in s),r.stderr[:180]),flush=True)
        return False
    print("OK",p.name,flush=True)
    return True
def shader(p):
    out=gen/(p.stem+".h")
    if out.exists() and out.stat().st_mtime_ns>p.stat().st_mtime_ns: return
    spv=gen/(p.name+".spv")
    subprocess.run([LOCAL/"android-ndk-r27d/shader-tools/windows-x86_64/glslc.exe","--target-env=vulkan1.0",p,"-o",spv],check=True)
    data=spv.read_bytes()
    out.write_text("const uint32_t "+p.stem+"[] = {"+",".join(hex(i[0]) for i in struct.iter_unpack("<I",data))+"};\n")
files=set()
shaders=set()
for d in ("util","spirv","vulkan","dxvk","dxbc","dxgi","d3d11"):
    folder=src/d
    for path in re.findall(r"'([^']+\.(?:cpp|c|vert|frag|geom|comp))'",(folder/"meson.build").read_text()):
        if any(term in path for term in ["win32","openvr","openxr","sdl2","gdi.cpp"]): continue
        p=(folder/path).resolve()
        (files if p.suffix in (".cpp",".c") else shaders).add(p)
files.add(ROOT/"android"/"android_wsi.cpp")
files.add(ROOT/"android"/"dx_present.cpp")
files.add(ROOT/"android"/"dx_guest.cpp")
files.add(ROOT/"android"/"dx"/"pixel_probe.cpp")
def paged_spirv(source):
    """Patch only the pinned trial translation unit, leaving the checkout intact."""
    if hashlib.sha256(source.encode("utf8")).hexdigest()!="25b4cee548f0c006383df230274874c2bc334c0ddd7ed940cba5f2a21d17b671":
        raise RuntimeError("Unexpected DXVK SPIR-V compression implementation")
    source=source.replace('#include "spirv_compression.h"',
                          '#include "spirv_compression.h"\n#include "spirv_cache.h"')
    source=source.replace("    m_mask.shrink_to_fit();",
        "    if (ori::shaderPages().store(m_mask, m_code)) return;\n    m_mask.shrink_to_fit();")
    source=source.replace("    uint32_t maskIdx = 0;", """    ori::Words page;
    const uint64_t* maskData = m_mask.data();
    const uint64_t* codeData = m_code.data();
    if (m_code.empty()) {
      page = ori::shaderPages().load(m_mask, m_size);
      maskData = page.data();
      codeData = maskData + (uint64_t(m_size) + NumMaskWords - 1) / NumMaskWords;
    }

    uint32_t maskIdx = 0;""")
    return source.replace("m_mask[maskIdx++]","maskData[maskIdx++]").replace("m_code[codeIdx++]","codeData[codeIdx++]")

def android_presenter(source):
    """Own each Android surface exactly once, including failed recreations."""
    if hashlib.sha256(source.encode("utf8")).hexdigest()!="fc91ecc01c03ce46620843acc18450d2a99e152467c778a1b3ab5e444ca51663":
        raise RuntimeError("Unexpected DXVK Vulkan presenter implementation")
    source=source.replace("    VkResult status = wsi::createSurface(m_window, m_vki, &m_surface);",
        "    VkSurfaceKHR surface = VK_NULL_HANDLE;\n    VkResult status = wsi::createSurface(m_window, m_vki, &surface);")
    source=source.replace("    VkBool32 supportStatus = VK_FALSE;",
        "    m_surface = surface;\n    VkBool32 supportStatus = VK_FALSE;")
    source=source.replace("        m_device.queueFamily, m_surface, &supportStatus)) != VK_SUCCESS)\n      return status;",
        "        m_device.queueFamily, m_surface, &supportStatus)) != VK_SUCCESS) {\n      destroySurface();\n      return status;\n    }")
    source=source.replace("      m_vki->vkDestroySurfaceKHR(m_vki->instance(), m_surface, nullptr);",
        "      destroySurface();")
    source=source.replace("    m_vkd->vkDestroySwapchainKHR(m_vkd->device(), m_swapchain, nullptr);",
        "    if (m_swapchain)\n      m_vkd->vkDestroySwapchainKHR(m_vkd->device(), m_swapchain, nullptr);")
    return source.replace("    m_vki->vkDestroySurfaceKHR(m_vki->instance(), m_surface, nullptr);",
        "    const auto surface = m_surface;\n    m_surface = VK_NULL_HANDLE;\n    if (surface)\n      m_vki->vkDestroySurfaceKHR(m_vki->instance(), surface, nullptr);")

if "--trial" in sys.argv:
    original=src/"vulkan/vulkan_presenter.cpp"
    trial=gen/"vulkan_android_presenter.cpp"
    data=android_presenter(original.read_text(encoding="utf8"))
    if not trial.exists() or trial.read_text(encoding="utf8")!=data:
        trial.write_text(data,encoding="utf8")
    files.remove(original)
    files.add(trial)
    flags.extend(["-I",str(original.parent)])
    original=src/"spirv/spirv_compression.cpp"
    trial=gen/"spirv_paged.cpp"
    header=ROOT/"android/dx/spirv_cache.h"
    data=paged_spirv(original.read_text(encoding="utf8"))
    data+="\n// "+hashlib.sha256(header.read_bytes()).hexdigest()+"\n"
    if not trial.exists() or trial.read_text(encoding="utf8")!=data:
        trial.write_text(data,encoding="utf8")
    files.remove(original)
    files.add(trial)
    flags.extend(["-I",str(original.parent)])
    import mobile_pipelines
    mobile_pipelines.instrument(src,gen,files,flags)
    import dx_bind_watch
    dx_bind_watch.instrument(src,gen,files,ROOT/"android/dx")
    import mobile_bindings
    mobile_bindings.instrument(src,gen,files,flags)
    import mobile_stream0
    mobile_stream0.instrument(src,gen,files,flags)
    import mobile_pool
    original=src/"dxvk/dxvk_memory.cpp"
    trial=gen/("dxvk_mobile_pool8.cpp" if compact else "dxvk_mobile_pool.cpp")
    data=mobile_pool.generate(original.read_text(encoding="utf8"),compact=compact)
    for header in [ROOT/"android/dx/pool_watch.h",original.with_suffix(".h")]:
        data+="\n// "+hashlib.sha256(header.read_bytes()).hexdigest()+"\n"
    if not trial.exists() or trial.read_text(encoding="utf8")!=data:
        trial.write_text(data,encoding="utf8")
    files.remove(original)
    files.add(trial)
    flags.extend(["-I",str(original.parent)])
if "--probe-present" in sys.argv:
    if "--trial" not in sys.argv or "--small" in sys.argv:
        raise SystemExit("Use --trial --probe-present")
    import mobile_present_probe
    original=src/"d3d11/d3d11_swapchain.cpp"
    trial=gen/"d3d11_present_probe.cpp"
    data=mobile_present_probe.generate(original.read_text(encoding="utf8"))
    if resume:
        from mobile_present_probe import resume_presenter, resume_wsi
        trial=gen/"d3d11_title_presenter.cpp"
        data=resume_presenter(data)
        wsi=ROOT/"android/android_wsi.cpp"
        updated=gen/"android_title_wsi.cpp"
        updated.write_text(resume_wsi(wsi.read_text(encoding="utf8")),encoding="utf8")
        files.remove(wsi)
        files.update((updated,ROOT/"android/dx/title_window.cpp"))
    if not trial.exists() or trial.read_text(encoding="utf8")!=data:
        trial.write_text(data,encoding="utf8")
    files.remove(original)
    files.add(trial)
    flags.extend(["-I",str(original.parent)])
if "--lanes" in sys.argv:
    if "--probe-present" not in sys.argv:raise SystemExit("Lanes requires the tested presentation path")
    original=src/"dxvk/dxvk_cs.cpp"
    trial=gen/"dxvk_cs_lanes.cpp"
    data=original.read_text(encoding="utf8")
    if hashlib.sha256(data.encode()).hexdigest()!="cea284ce41eeaac5ac4fde0e2eb6f1ffcea06623da61c859e6627d655d6c94af":
        raise ValueError("Recheck DXVK command thread lifetime")
    marker='    env::setThreadName("dxvk-cs");'
    assert data.count(marker)==1
    data='extern "C" void ori_cs_register(int);\n'+data.replace(marker,marker+"""
    struct Registration {
      Registration() { ori_cs_register(1); }
      ~Registration() { ori_cs_register(0); }
    } registration;""")
    if not trial.exists() or trial.read_text(encoding="utf8")!=data:
        trial.write_text(data,encoding="utf8")
    files.remove(original)
    files.update((trial,ROOT/"android/dx/render_lanes.c"))
    flags.extend(["-I",str(original.parent)])
if "--stage-updates" in sys.argv:
    if "--lanes" not in sys.argv:raise SystemExit("Use --trial --probe-present --lanes --stage-updates")
    from poco_update_trial import stage_updates
    original=gen/"watch_dxvk_context.cpp"
    data=stage_updates(original.read_text(encoding="utf8"))
    trial=gen/"staged_dxvk_context.cpp"
    if not trial.exists() or trial.read_text(encoding="utf8")!=data:
        trial.write_text(data,encoding="utf8")
    files.remove(original)
    files.add(trial)
with ThreadPoolExecutor(max_workers=4) as pool:
    list(pool.map(shader,shaders))
    if "--small" in sys.argv:
        files={p for p in files if p.name in ("dxgi_main.cpp","d3d11_main.cpp","dxvk_instance.cpp","android_wsi.cpp","dxbc_compiler.cpp","util_env_linux.cpp")}
    ok=list(pool.map(compile_one,sorted(files)))
    print("Compiled",sum(ok),"/",len(files))
    if not all(ok): raise SystemExit(1)
if "--small" in sys.argv: raise SystemExit(0)
target=build/"trial" if "--trial" in sys.argv else build
if "--probe-present" in sys.argv:target=build/"probe-present"
if "--lanes" in sys.argv:target=build/"render-lanes"
if "--stage-updates" in sys.argv:target=build/"stage-updates"
if compact:target=build/"compact-pool"
if resume:target=build/"title-window"
target.mkdir(exist_ok=True)
link=[BIN/"clang++.exe","--target=aarch64-linux-android28","-static-libstdc++","-Wl,-z,max-page-size=16384","-Wl,--no-undefined","-Wl,--gc-sections","-Wl,--strip-all"]
rsp=(target if "--probe-present" in sys.argv else build)/"objects.rsp"
rsp.write_text("\n".join('"'+obj(p).as_posix()+'"' for p in sorted(files)))
subprocess.run([*link,"-shared","-Wl,-soname,libdxandroid.so","@"+str(rsp),"-lvulkan","-llog","-landroid","-lz","-o",target/"libdxandroid.so"],check=True)
