// Probe only. Does not create a device, a surface or a swapchain.
#include <vulkan/vulkan.h>
#include <stdio.h>
#include <stdlib.h>
int main(void) {
    VkApplicationInfo app={.sType=VK_STRUCTURE_TYPE_APPLICATION_INFO,.pApplicationName="GPU caps",.apiVersion=VK_API_VERSION_1_2};
    VkInstanceCreateInfo ci={.sType=VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,.pApplicationInfo=&app};
    VkInstance instance;
    if(vkCreateInstance(&ci,NULL,&instance)!=VK_SUCCESS) return 2;
    VkPhysicalDevice gpu;
    uint32_t n=1;
    VkResult result=vkEnumeratePhysicalDevices(instance,&n,&gpu);
    if(!n || (result!=VK_SUCCESS && result!=VK_INCOMPLETE)) return 3;
    VkPhysicalDeviceProperties props;
    vkGetPhysicalDeviceProperties(gpu,&props);
    uint32_t ver=props.apiVersion;
    printf("name=%s\nvulkan=%d.%d.%d\npushBytes=%u\n",props.deviceName,
           VK_VERSION_MAJOR(ver),VK_VERSION_MINOR(ver),VK_VERSION_PATCH(ver),props.limits.maxPushConstantsSize);
    VkPhysicalDeviceVulkan12Features f12={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES};
    VkPhysicalDeviceFeatures2 f={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2,.pNext=&f12};
    vkGetPhysicalDeviceFeatures2(gpu,&f);
#define SHOW(o,x) printf(#x "=%d\n",(o).x)
    SHOW(f12,shaderOutputLayer); SHOW(f12,shaderOutputViewportIndex);
    SHOW(f12,scalarBlockLayout); SHOW(f12,descriptorIndexing); SHOW(f12,shaderInt8);
    SHOW(f.features,shaderInt16); SHOW(f.features,shaderInt64); SHOW(f.features,geometryShader);
    SHOW(f.features,textureCompressionBC); SHOW(f.features,textureCompressionASTC_LDR);
    SHOW(f.features,tessellationShader); SHOW(f.features,depthClamp);
    SHOW(f.features,depthBiasClamp); SHOW(f.features,shaderClipDistance); SHOW(f.features,shaderCullDistance);
    SHOW(f.features,sampleRateShading); SHOW(f.features,shaderStorageImageWriteWithoutFormat);
    SHOW(f.features,occlusionQueryPrecise); SHOW(f.features,independentBlend); SHOW(f.features,multiViewport);
    SHOW(f.features,fullDrawIndexUint32); SHOW(f.features,shaderImageGatherExtended);
    SHOW(f.features,imageCubeArray); SHOW(f.features,drawIndirectFirstInstance);
    SHOW(f.features,fragmentStoresAndAtomics); SHOW(f.features,multiDrawIndirect);
    SHOW(f.features,dualSrcBlend); SHOW(f.features,fillModeNonSolid);
    if(vkEnumerateDeviceExtensionProperties(gpu,NULL,&n,NULL)!=VK_SUCCESS) return 4;
    VkExtensionProperties *ext=calloc(n,sizeof(*ext));
    if(!ext || vkEnumerateDeviceExtensionProperties(gpu,NULL,&n,ext)!=VK_SUCCESS) return 5;
    for(unsigned i=0;i<n;i++) printf("%s=%u\n",ext[i].extensionName,ext[i].specVersion);
    free(ext);
    vkDestroyInstance(instance,NULL);
    return 0;
}
