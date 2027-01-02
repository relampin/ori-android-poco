"""Instrument only a generated Android copy of the pinned DXVK swapchain."""
import hashlib

HEADER = r'''
#include <cstdlib>
#include <ctime>
#include <android/log.h>

namespace {
  struct PresentProbe {
    const bool bench = std::getenv("ORI_PRESENT_BENCH") != nullptr;
    const bool reuse = std::getenv("ORI_PRESENT_REUSE") != nullptr;
    const bool enabled = std::getenv("ORI_PRESENT_PROBE") != nullptr;
    using U = unsigned long long;
    U flush=0, sync=0, acquire=0, latency=0, recreate=0;
    unsigned calls=0, rebuilds=0, previousSuboptimal=0, previousOutdated=0;
    unsigned previousOther=0, acquireRetry=0, acquireSuboptimal=0;
    U tick() const {
      if (!enabled) return 0;
      timespec t = {};
      clock_gettime(CLOCK_MONOTONIC, &t);
      return U(t.tv_sec)*1000000000ull + t.tv_nsec;
    }
    void report(dxvk::DxvkDevice* device, U frame, unsigned width, unsigned height) {
      if (!enabled || ++calls < 120) return;
      auto ctr = device->getStatCounters();
      using C = dxvk::DxvkStatCounter;
      __android_log_print(ANDROID_LOG_INFO,"OriTextures",
          "PresentProbe id=%llu size=%ux%u calls=%u recreate=%u suboptimal=%u outdated=%u other=%u "
          "acquireRetry=%u acquireSuboptimal=%u flushUs=%llu syncUs=%llu acquireUs=%llu "
          "latencyUs=%llu recreateUs=%llu queueTotal=%llu presentsTotal=%llu drawsTotal=%llu passesTotal=%llu",
          frame,width,height,calls,rebuilds,previousSuboptimal,previousOutdated,previousOther,
          acquireRetry,acquireSuboptimal,flush/1000,sync/1000,acquire/1000,latency/1000,recreate/1000,
          U(ctr.getCtr(C::QueueSubmitCount)),U(ctr.getCtr(C::QueuePresentCount)),
          U(ctr.getCtr(C::CmdDrawCalls)),U(ctr.getCtr(C::CmdRenderPassCount)));
      flush=sync=acquire=latency=recreate=0;
      calls=rebuilds=previousSuboptimal=previousOutdated=previousOther=acquireRetry=acquireSuboptimal=0;
    }
  };
  thread_local PresentProbe oriProbe;
}
'''


def resume_wsi(src):
    win="return reinterpret_cast<ANativeWindow*>(w);"
    if src.count(win)!=1:
        raise ValueError("Unexpected Android window mapping")
    return ('extern "C" void* ori_active_window(void*);\n'+
            src.replace(win,"return static_cast<ANativeWindow*>(ori_active_window(w));"))


def resume_presenter(src):
    """Replace only the presentation target. Keep the guest back buffer."""
    marker="    if (m_presenter == nullptr)\n      CreatePresenter();"
    if src.count(marker)!=1:
        raise ValueError("Unexpected DXVK presenter initialization")
    update=r"""
    HWND activeWindow = reinterpret_cast<HWND>(ori_active_window(m_window));
    if (activeWindow != m_window) {
      m_device->waitForSubmission(&m_presentStatus);
      m_device->waitForIdle();
      if (m_device->getDeviceStatus() != VK_SUCCESS)
        return DXGI_ERROR_DEVICE_RESET;
      m_imageViews.clear();
      m_presenter = nullptr;
      m_presentStatus.result = VK_SUCCESS;
      m_window = activeWindow;
      CreatePresenter();
      m_dirty = m_vsync;
      __android_log_print(ANDROID_LOG_INFO, "OriNative",
        "ScreenSwap ready width=%u height=%u", m_desc.Width, m_desc.Height);
    }
"""
    return ('extern "C" void* ori_active_window(void*);\n'+src.replace(marker,update+marker))


def generate(src):
    if hashlib.sha256(src.encode()).hexdigest() != "6db5413e377e28d995daea281b0c21d5f79a1e907cd23d4d57d4b054a6084fb7":
        raise ValueError("Unexpected DXVK swapchain source")

    def after(tag,addition):
        nonlocal src
        if src.count(tag)!=1:
            raise ValueError("Missing or ambiguous anchor "+tag)
        src=src.replace(tag,tag+"\n"+addition)

    after('#include "d3d11_swapchain.h"',HEADER)
    after("    // Flush pending rendering commands before","    auto probeStart = oriProbe.tick();")
    after("    immediateContext->Flush();","    if (oriProbe.enabled) oriProbe.flush += oriProbe.tick()-probeStart;")
    after("    for (uint32_t i = 0; i < SyncInterval || i < 1; i++) {","      probeStart = oriProbe.tick();")
    after("      SynchronizePresent();","      if (oriProbe.enabled) oriProbe.sync += oriProbe.tick()-probeStart;")
    after("      uint32_t imageIndex = 0;","      probeStart = oriProbe.tick();")
    after("      while (status != VK_SUCCESS && status != VK_SUBOPTIMAL_KHR) {",
          "        if (oriProbe.enabled) ++oriProbe.acquireRetry;")
    after("      // Resolve back buffer if it is multisampled. We\n      // only have to do it only for the first frame.",
          """      if (oriProbe.enabled) {
        oriProbe.acquire += oriProbe.tick()-probeStart;
        oriProbe.acquireSuboptimal += status == VK_SUBOPTIMAL_KHR;
      }""")
    after("      SubmitPresent(immediateContext, sync, i);\n    }","    probeStart = oriProbe.tick();")
    after("    SyncFrameLatency();","""    if (oriProbe.enabled) {
      oriProbe.latency += oriProbe.tick()-probeStart;
      oriProbe.report(m_device.ptr(),m_frameId,m_desc.Width,m_desc.Height);
    }""")
    after("    VkResult status = m_device->waitForSubmission(&m_presentStatus);",
          """    if (oriProbe.enabled && status != VK_SUCCESS) {
      if (status == VK_SUBOPTIMAL_KHR) ++oriProbe.previousSuboptimal;
      else if (status == VK_ERROR_OUT_OF_DATE_KHR) ++oriProbe.previousOutdated;
      else ++oriProbe.previousOther;
    }""")
    # The Vulkan WSI contract permits successful presentation with a
    # suboptimal swapchain. Keep every error and dirty-surface path intact.
    rebuild = "    if (status != VK_SUCCESS)\n      RecreateSwapChain(m_vsync);"
    if src.count(rebuild)!=1:
        raise ValueError("Unexpected present completion handling")
    src=src.replace(rebuild, """    const auto frame = m_frameId - DXGI_MAX_SWAP_CHAIN_BUFFERS;
    const bool reuse = oriProbe.bench ? (frame > 600 && frame <= 1320) : oriProbe.reuse;
    if (oriProbe.bench && (frame == 1 || frame == 601 || frame == 1321))
      __android_log_print(ANDROID_LOG_INFO,"OriTextures","SwapTrial frame=%llu reuse=%u",
        (unsigned long long)frame,unsigned(reuse));
    if (status == VK_SUBOPTIMAL_KHR && reuse && m_presenter->hasSwapChain()
        && ((m_desc.Width == 1280 && m_desc.Height == 720) ||
            (m_desc.Width == 1920 && m_desc.Height == 1080 && std::getenv("ORI_FHD")))) {
      const auto info = m_presenter->info();
      if (info.imageExtent.width == m_desc.Width && info.imageExtent.height == m_desc.Height)
        return;
    }
""" + rebuild)
    after("  void D3D11SwapChain::RecreateSwapChain(BOOL Vsync) {",
          """    struct MeasureRebuild {
      PresentProbe::U start = oriProbe.tick();
      ~MeasureRebuild() {
        if (oriProbe.enabled) {
          ++oriProbe.rebuilds;
          oriProbe.recreate += oriProbe.tick()-start;
        }
      }
    } timing;""")
    return src
