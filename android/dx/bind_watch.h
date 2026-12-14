// Injected into the two diagnostic translation units by tools/dx_bind_watch.py.
#include "dxvk/dxvk_graphics.h"
#include "dxbc/dxbc_util.h"
#include <android/log.h>
#include <array>
#include <cstdlib>
#include <mutex>

namespace dxvk::ori_watch {
inline bool selected(const DxvkGraphicsPipelineShaders& pair) {
  static const bool enabled = std::getenv("ORI_PASS_INPUTS") != nullptr;
  if (!enabled || pair.fs == nullptr || pair.vs == nullptr) return false;
  static const Sha1Hash keys[] = {
    /* ORI_STAGE_KEYS */
  };
  const auto digest = pair.fs->getShaderKey().sha1();
  for (const auto& key : keys)
    if (digest == key) return true;
  return false;
}

// One bounded set per event type. Pipeline creation can run on worker threads.
template<size_t N>
inline bool first(const Sha1Hash& ps, const Sha1Hash& vs, const std::array<unsigned, N>& values) {
  struct Record { Sha1Hash ps, vs; std::array<unsigned, N> values; };
  static std::mutex lock;
  static Record seen[64];
  static unsigned count = 0;
  std::lock_guard<std::mutex> guard(lock);
  if (count == 64) return false;
  for (unsigned i = 0; i < count; ++i)
    if (seen[i].ps == ps && seen[i].vs == vs && seen[i].values == values) return false;
  seen[count++] = {ps, vs, values};
  return true;
}

// Read DXVK's own computed mask immediately before it eliminates missing inputs.
inline void inputs(const DxvkGraphicsPipelineShaders& pair, VkShaderStageFlagBits stage,
                   unsigned missing) noexcept {
  try {
    if ((stage != VK_SHADER_STAGE_VERTEX_BIT && stage != VK_SHADER_STAGE_FRAGMENT_BIT)
        || !selected(pair)) return;
    const auto ps = pair.fs->getShaderKey().sha1(), vs = pair.vs->getShaderKey().sha1();
    if (first(ps, vs, std::array<unsigned, 2>{unsigned(stage), missing}))
      __android_log_print(ANDROID_LOG_INFO, "OriTextures",
        "VkInputs ps=%s vs=%s stage=%s undefinedInputs=%x", ps.toString().c_str(),
        vs.toString().c_str(), stage == VK_SHADER_STAGE_VERTEX_BIT ? "VS" : "PS", missing);
  } catch (...) { }
}

// bindMask uses compact Vulkan binding indices. Translate misses back to D3D slots.
// Count every missing descriptor, including high SRV slots beyond the printed masks.
template<typename Resources>
inline void descriptors(const DxvkGraphicsPipelineShaders& pair, const DxvkPipelineLayout& layout,
                        const DxvkBindingMask& bound, const Resources& resources) noexcept {
  try {
    if (!selected(pair)) return;
    std::array<unsigned, 8> values{layout.bindingCount()};
    for (unsigned i = 0; i < layout.bindingCount(); ++i) {
      const auto& binding = layout.binding(i);
      // DXVK substitutes a null standalone sampler without clearing its mask bit.
      const bool dummySampler = binding.type == VK_DESCRIPTOR_TYPE_SAMPLER
                             && resources[binding.slot].sampler == nullptr;
      if (bound.test(i) && !dummySampler) continue;
      ++values[1];
      auto mark = [&](DxbcProgramType stage, unsigned index) {
        unsigned slot = binding.slot - computeSrvBinding(stage, 0);
        if (slot < 32) values[index] |= 1u << slot;
        slot = binding.slot - computeSamplerBinding(stage, 0);
        if (slot < DxbcSamplerBindingCount) values[index+1] |= 1u << slot;
        slot = binding.slot - computeConstantBufferBinding(stage, 0);
        if (slot < DxbcConstBufBindingCount) values[index+2] |= 1u << slot;
      };
      if (binding.stages & VK_SHADER_STAGE_FRAGMENT_BIT) mark(DxbcProgramType::PixelShader, 2);
      if (binding.stages & VK_SHADER_STAGE_VERTEX_BIT) mark(DxbcProgramType::VertexShader, 5);
    }
    const auto ps = pair.fs->getShaderKey().sha1(), vs = pair.vs->getShaderKey().sha1();
    if (first(ps, vs, values))
      __android_log_print(ANDROID_LOG_INFO, "OriTextures",
        "VkDescriptors ps=%s vs=%s total=%u missing=%u psMissingSrv=%x psMissingSampler=%x psMissingCb=%x vsMissingSrv=%x vsMissingSampler=%x vsMissingCb=%x",
        ps.toString().c_str(), vs.toString().c_str(), values[0], values[1], values[2],
        values[3], values[4], values[5], values[6], values[7]);
  } catch (...) { }
}
}
