"""Generate the Android-only memory pool code from the pinned source."""
import hashlib

def generate(src, *, compact=False):
    if hashlib.sha256(src.encode()).hexdigest()!="82f285a95af9ed9b88366ab034f419ade9accfef3d65bf5c2b5a3bfc278f891a":
        raise ValueError("DXVK memory source has changed")
    edits=[
        ('#include "dxvk_device.h"','#include "dxvk_device.h"\n#include "pool_watch.h"\n#include <cstdlib>\n#include <android/log.h>'),
        ('VkDeviceSize chunkSize = 32 << 20;', '''const bool smallPool = std::getenv("ORI_POOL16") != nullptr;
    const bool fhdTrial = smallPool && std::getenv("ORI_FHD") && std::getenv("ORI_FHD_POOL8");
    const int poolMiB = fhdTrial ? 8 : smallPool ? 16 : 32;
    VkDeviceSize chunkSize = VkDeviceSize(poolMiB) << 20;
    if (!memTypeId) __android_log_print(ANDROID_LOG_INFO, "OriTextures",
      "Pool chunkMiB=%d", poolMiB);'''),
        ('    if (m_vkd->vkAllocateMemory(', '''    if (size >= (32ull << 20) && std::getenv("ORI_LOG_BIG")) {
      uint64_t stats[4]; oriGpuBytes(stats);
      __android_log_print(ANDROID_LOG_INFO, "OriTextures",
        "VkAlloc sizeKiB=%llu type=%u dedicated=%d reservedKiB=%llu usedKiB=%llu",
        (unsigned long long)(size >> 10), info.memoryTypeIndex, dedAllocInfo != nullptr,
        (unsigned long long)(stats[0] >> 10), (unsigned long long)(stats[1] >> 10));
    }
    if (m_vkd->vkAllocateMemory('''),
        ('type->heap->stats.memoryAllocated += size;', 'type->heap->stats.memoryAllocated += size;\n    ori_pool::add(size);'),
        ('type->heap->stats.memoryAllocated -= memory.memSize;', 'type->heap->stats.memoryAllocated -= memory.memSize;\n    ori_pool::release(memory.memSize);'),
        ('type->heap->stats.memoryUsed += memory.m_length;', '{ type->heap->stats.memoryUsed += memory.m_length; ori_pool::bind(memory.m_length); }'),
        ('memory.m_type->heap->stats.memoryUsed -= memory.m_length;', 'memory.m_type->heap->stats.memoryUsed -= memory.m_length;\n    ori_pool::unbind(memory.m_length);'),
        ('chunk->free(offset, length);', 'chunk->free(offset, length);\n    ori_pool::trim(type->chunks,chunk);'),
    ]
    for old,new in edits:
        if src.count(old)!=1:raise ValueError("Unexpected DXVK source "+old)
        src=src.replace(old,new)
    if compact:
        # Separate experimental library. Only the 720p staged transfer
        # route can opt in. Dedicated requests keep their original size.
        old = "const int poolMiB = fhdTrial ? 8 : smallPool ? 16 : 32;"
        if src.count(old) != 1:
            raise ValueError("Unexpected allocator policy")
        src = "#include <cstring>\n" + src.replace(old, '''const char* resources = std::getenv("ORI_RESOURCES");
    const bool compactTrial = smallPool && !std::getenv("ORI_FHD")
      && resources && !std::strcmp(resources, "base");
    const int poolMiB = (fhdTrial || compactTrial) ? 8 : smallPool ? 16 : 32;''')
    return src
