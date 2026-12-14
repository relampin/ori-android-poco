"""Apply the minimal Android build adaptations to our own pinned checkout."""
from build import LOCAL
from pathlib import Path
import subprocess,hashlib
repo=LOCAL/"dxvk-native"
revision="c8dc91fabd00cac11d697ccf07426e798393cd40"
def patch(path,edits):
    dst=repo/path
    data=subprocess.check_output(["git","-C",repo,"show",revision+":"+path])
    new=data.decode("utf8")
    for a,b in edits:
        if a not in new: raise ValueError(path+": unmatched edit")
        new=new.replace(a,b)
    current=dst.read_bytes().replace(b"\r\n",b"\n")
    if current==new.encode(): return
    if path=="src/d3d11/d3d11_device.cpp" and current==new.replace(' || std::getenv("ORI_DX_MOBILE")','').encode(): current=data
    # Upgrade the previously generated mobile feature mask only.
    if path=="src/d3d11/d3d11_device.cpp" and hashlib.sha256(current).hexdigest()=="1970a9497d4b7b71a8135b994304dcee7adf7cfc8b47e62ffa57c81917e90fcf": current=data
    if current!=data: raise RuntimeError("Unexpected local changes to "+path)
    dst.write_bytes(new.encode())
patch("src/util/util_bit.h",[
    ("inline uint32_t tzcnt(uint32_t n) {\n    #if defined(_MSC_VER)",
     "inline uint32_t tzcnt(uint32_t n) {\n    #if defined(__aarch64__)\n    return n ? __builtin_ctz(n) : 32;\n    #elif defined(_MSC_VER)")])
# DXGI and D3D11 are linked together, only one logging singleton is needed.
patch("src/dxgi/dxgi_main.cpp",[('Logger Logger::s_instance("dxgi.log");','// Logger is defined by d3d11_main.')])

# The experimental path is opt-in for the limited RGBA test. No unsupported
# Vulkan feature is requested. The engine must not assume full D3D compliance.
flags=["fillModeNonSolid","textureCompressionBC","shaderClipDistance","shaderCullDistance","multiViewport","dualSrcBlend"]
code="    if (std::getenv(\"ORI_DX_RGBA_TEST\") || std::getenv(\"ORI_DX_MOBILE\")) {\n"
for item in flags:
    code+=f"      enabled.core.features.{item}=supported.core.features.{item};\n"
code+="      enabled.extTransformFeedback.geometryStreams = supported.extTransformFeedback.geometryStreams;\n    }\n"

# Android promotes viewport and layer export to core Vulkan 1.2. Query the
# features before enabling them and avoid duplicate pNext declarations.
patch("src/dxvk/dxvk_instance.cpp",[("appInfo.apiVersion            = VK_MAKE_VERSION(1, 1, 0);",
    "appInfo.apiVersion            = VK_MAKE_VERSION(1, 2, 0);")])
mobile12="""    VkPhysicalDeviceVulkan12Features mobile12 = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES};
    if (deviceProperties().apiVersion >= VK_API_VERSION_1_2) {
      VkPhysicalDeviceVulkan12Features avail = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES};
      VkPhysicalDeviceFeatures2 q = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2, &avail};
      m_vki->vkGetPhysicalDeviceFeatures2(m_handle, &q);
      mobile12.shaderOutputLayer = avail.shaderOutputLayer;
      mobile12.shaderOutputViewportIndex = avail.shaderOutputViewportIndex;
      mobile12.drawIndirectCount = avail.drawIndirectCount && devExtensions.khrDrawIndirectCount;
      mobile12.samplerMirrorClampToEdge = avail.samplerMirrorClampToEdge && devExtensions.khrSamplerMirrorClampToEdge;
      mobile12.hostQueryReset = enabledFeatures.extHostQueryReset.hostQueryReset;
      mobile12.bufferDeviceAddress = enabledFeatures.khrBufferDeviceAddress.bufferDeviceAddress;
      vk::removeStructFromPNextChain(&enabledFeatures.core.pNext, VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_HOST_QUERY_RESET_FEATURES);
      vk::removeStructFromPNextChain(&enabledFeatures.core.pNext, VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_BUFFER_DEVICE_ADDRESS_FEATURES);
      mobile12.pNext = std::exchange(enabledFeatures.core.pNext, &mobile12);
    }
"""
patch("src/dxvk/dxvk_adapter.cpp",[("    VkDeviceCreateInfo info;",mobile12+"    VkDeviceCreateInfo info;")])
supports="""  static bool mobileLayerOutput(const Rc<DxvkAdapter>& adapter) {
    if (adapter->deviceProperties().apiVersion < VK_API_VERSION_1_2) return false;
    VkPhysicalDeviceVulkan12Features avail = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES};
    VkPhysicalDeviceFeatures2 q = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2, &avail};
    adapter->vki()->vkGetPhysicalDeviceFeatures2(adapter->handle(), &q);
    return avail.shaderOutputViewportIndex && avail.shaderOutputLayer;
  }
"""
patch("src/d3d11/d3d11_device.cpp",[
    ("    return enabled;\n",code+"    return enabled;\n"),
    ("namespace dxvk {","namespace dxvk {\n"+supports),
    ("= extensions.extShaderViewportIndexLayer;","= extensions.extShaderViewportIndexLayer || mobileLayerOutput(m_dxvkAdapter);"),
    ("&& !m_dxvkDevice->extensions().extShaderViewportIndexLayer)",
     "&& !m_dxvkDevice->extensions().extShaderViewportIndexLayer && !mobileLayerOutput(m_dxvkAdapter))")])

# Keep mobile Vulkan pools modest. Larger requests still get dedicated buffers.
patch("src/dxvk/dxvk_memory.cpp",[
    ("// Default to a chunk size of 128 MiB","// Android shared memory pool"),
    ("VkDeviceSize chunkSize = 128 << 20;","VkDeviceSize chunkSize = 32 << 20;")])
patch("src/dxvk/dxvk_staging.cpp",[
    ("MaxBufferSize","(VkDeviceSize(8) << 20)"),
    ("m_buffers.size() < MaxBufferCount","m_buffers.size() < 1u")])

# A nonvirtual query. Does not change layout or ownership of DXVK objects.
patch("src/dxvk/dxvk_memory.h",[
    ("    ~DxvkMemoryChunk();", """    ~DxvkMemoryChunk();
    VkDeviceSize oriIdleBytes() const {
      return m_freeList.size() == 1 && m_freeList[0].offset == 0 &&
        m_freeList[0].length == m_memory.memSize ? m_memory.memSize : 0;
    }""")])
