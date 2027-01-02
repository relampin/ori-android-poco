// A single replacement is allowed at the paused title. The owner keeps
// the original ANativeWindow alive as the guest's stable DXGI handle.
#include <android/native_window.h>
#include <atomic>

namespace {
    std::atomic<ANativeWindow*> original{nullptr};
    std::atomic<ANativeWindow*> replacement{nullptr};
}

// Only the activity publishes a replacement, before waking the Unity worker.
extern "C" int ori_resume_window(ANativeWindow* old, ANativeWindow* next) {
    if (!old || !next || old == next || replacement.load()
        || ANativeWindow_getWidth(next) != 1920 || ANativeWindow_getHeight(next) != 1080)
        return 0;
    ANativeWindow_acquire(next);
    original.store(old, std::memory_order_relaxed);
    replacement.store(next, std::memory_order_release);
    return 1;
}

extern "C" void* ori_active_window(void* handle) {
    auto* next = replacement.load(std::memory_order_acquire);
    return next && handle == original.load(std::memory_order_relaxed) ? next : handle;
}

// Called with the executor and presentation threads stopped, before releasing
// the original display. Never transfer a guest texture or Vulkan allocation.
extern "C" void ori_release_window() {
    auto* next = replacement.exchange(nullptr);
    original.store(nullptr);
    if (next) ANativeWindow_release(next);
}
