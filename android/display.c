// Android Vulkan presentation path. No engine or asset data is required for
// calibration. The graphics queue renders one full-screen triangle into a real
// swapchain. Android checks the resulting surface independently with PixelCopy.
#define VK_USE_PLATFORM_ANDROID_KHR
#include <vulkan/vulkan.h>
#include <android/native_window_jni.h>
#include <stdlib.h>
#include <stdio.h>
#include "monitor.h"

typedef struct {
    ANativeWindow *window;
    VkInstance instance;
    VkSurfaceKHR surface;
    VkDevice device;
    VkSwapchainKHR chain;
    VkCommandPool pool;
    VkSemaphore available,ready;
    VkShaderModule vs,fs;
    VkPipelineLayout layout;
    VkPipeline pipe;
    VkImageView target;
    VkRenderPass pass;
    VkFramebuffer framebuffer;
} Display;

static Display d;
static void close_display(void) {
    VkDevice v=d.device;
    if(v) {
        vkDeviceWaitIdle(v);
        vkDestroyCommandPool(v,d.pool,NULL);
        vkDestroySemaphore(v,d.ready,NULL);
        vkDestroySemaphore(v,d.available,NULL);
        vkDestroyFramebuffer(v,d.framebuffer,NULL);
        vkDestroyImageView(v,d.target,NULL);
        vkDestroyPipeline(v,d.pipe,NULL);
        vkDestroyPipelineLayout(v,d.layout,NULL);
        vkDestroyShaderModule(v,d.fs,NULL);
        vkDestroyShaderModule(v,d.vs,NULL);
        vkDestroyRenderPass(v,d.pass,NULL);
        vkDestroySwapchainKHR(v,d.chain,NULL);
        vkDestroyDevice(v,NULL);
    }
    if(d.surface) vkDestroySurfaceKHR(d.instance,d.surface,NULL);
    if(d.instance) vkDestroyInstance(d.instance,NULL);
    if(d.window) ANativeWindow_release(d.window);
    d=(Display){0};
}

#define CHECK(call) do { VkResult r=(call); if(r!=VK_SUCCESS && r!=VK_SUBOPTIMAL_KHR) { \
    snprintf(reply,160,"VkResult %d / L%d",r,__LINE__); goto failed; } } while(0)
#define NEED(expr,reason) do { if(!(expr)) {snprintf(reply,160,"%s",reason); goto failed;} } while(0)

static void present(JNIEnv *env,jobject surface,char reply[160]) {
    close_display();
    d.window=ANativeWindow_fromSurface(env,surface);
    NEED(d.window,"Surface");
    const char *extensions[]={VK_KHR_SURFACE_EXTENSION_NAME,VK_KHR_ANDROID_SURFACE_EXTENSION_NAME};
    VkInstanceCreateInfo ic={.sType=VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,
        .enabledExtensionCount=2,.ppEnabledExtensionNames=extensions};
    CHECK(vkCreateInstance(&ic,NULL,&d.instance));
    VkAndroidSurfaceCreateInfoKHR si={.sType=VK_STRUCTURE_TYPE_ANDROID_SURFACE_CREATE_INFO_KHR,.window=d.window};
    CHECK(vkCreateAndroidSurfaceKHR(d.instance,&si,NULL,&d.surface));
    VkPhysicalDevice gpu[8];
    uint32_t n=8, family=UINT32_MAX;
    CHECK(vkEnumeratePhysicalDevices(d.instance,&n,gpu));
    NEED(n,"GPU");
    VkPhysicalDevice g=gpu[0];
    VkQueueFamilyProperties qprops[32];
    n=32;
    vkGetPhysicalDeviceQueueFamilyProperties(g,&n,qprops);
    for(uint32_t i=0;i<n;i++) {
        VkBool32 ok=0;
        CHECK(vkGetPhysicalDeviceSurfaceSupportKHR(g,i,d.surface,&ok));
        if(ok && (qprops[i].queueFlags&VK_QUEUE_GRAPHICS_BIT)) { family=i; break; }
    }
    NEED(family!=UINT32_MAX,"Graphics queue");
    const float priority=1;
    VkDeviceQueueCreateInfo qi={.sType=VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,
        .queueFamilyIndex=family,.queueCount=1,.pQueuePriorities=&priority};
    const char *devext=VK_KHR_SWAPCHAIN_EXTENSION_NAME;
    VkDeviceCreateInfo dc={.sType=VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,.queueCreateInfoCount=1,
        .pQueueCreateInfos=&qi,.enabledExtensionCount=1,.ppEnabledExtensionNames=&devext};
    CHECK(vkCreateDevice(g,&dc,NULL,&d.device));
    VkDevice v=d.device;
    VkQueue q;
    vkGetDeviceQueue(v,family,0,&q);
    VkSurfaceCapabilitiesKHR caps;
    CHECK(vkGetPhysicalDeviceSurfaceCapabilitiesKHR(g,d.surface,&caps));
    VkSurfaceFormatKHR formats[64];
    n=64;
    CHECK(vkGetPhysicalDeviceSurfaceFormatsKHR(g,d.surface,&n,formats));
    VkFormat fmt=VK_FORMAT_UNDEFINED;
    for(uint32_t i=0;i<n;i++) {
        if(formats[i].colorSpace==VK_COLOR_SPACE_SRGB_NONLINEAR_KHR &&
           (formats[i].format==VK_FORMAT_R8G8B8A8_UNORM || formats[i].format==VK_FORMAT_B8G8R8A8_UNORM)) {
            fmt=formats[i].format; break;
        }
    }
    NEED(fmt!=VK_FORMAT_UNDEFINED,"RGBA8");
    VkExtent2D size=caps.currentExtent;
    if(size.width==UINT32_MAX) size=(VkExtent2D){ANativeWindow_getWidth(d.window),ANativeWindow_getHeight(d.window)};
    NEED(size.width && size.height,"Extent");
    uint32_t count=caps.minImageCount+1;
    if(caps.maxImageCount && count>caps.maxImageCount) count=caps.maxImageCount;
    VkSwapchainCreateInfoKHR sc={.sType=VK_STRUCTURE_TYPE_SWAPCHAIN_CREATE_INFO_KHR,
        .surface=d.surface,.minImageCount=count,.imageFormat=fmt,.imageColorSpace=VK_COLOR_SPACE_SRGB_NONLINEAR_KHR,
        .imageExtent=size,.imageArrayLayers=1,.imageUsage=VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT,
        .imageSharingMode=VK_SHARING_MODE_EXCLUSIVE,.preTransform=caps.currentTransform,
        .compositeAlpha=(caps.supportedCompositeAlpha&VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR)?
            VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR:VK_COMPOSITE_ALPHA_INHERIT_BIT_KHR,
        .presentMode=VK_PRESENT_MODE_FIFO_KHR,.clipped=VK_TRUE};
    CHECK(vkCreateSwapchainKHR(v,&sc,NULL,&d.chain));
    VkImage images[16];
    n=16;
    CHECK(vkGetSwapchainImagesKHR(v,d.chain,&n,images));
    VkSemaphoreCreateInfo sem={.sType=VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO};
    CHECK(vkCreateSemaphore(v,&sem,NULL,&d.available));
    CHECK(vkCreateSemaphore(v,&sem,NULL,&d.ready));
    uint32_t index;
    CHECK(vkAcquireNextImageKHR(v,d.chain,1000000000ull,d.available,VK_NULL_HANDLE,&index));
    VkImageViewCreateInfo iv={.sType=VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO,
        .image=images[index],.viewType=VK_IMAGE_VIEW_TYPE_2D,.format=fmt,
        .subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1}};
    CHECK(vkCreateImageView(v,&iv,NULL,&d.target));
    VkAttachmentDescription attachment={.format=fmt,.samples=VK_SAMPLE_COUNT_1_BIT,
        .loadOp=VK_ATTACHMENT_LOAD_OP_DONT_CARE,.storeOp=VK_ATTACHMENT_STORE_OP_STORE,
        .stencilLoadOp=VK_ATTACHMENT_LOAD_OP_DONT_CARE,.stencilStoreOp=VK_ATTACHMENT_STORE_OP_DONT_CARE,
        .initialLayout=VK_IMAGE_LAYOUT_UNDEFINED,.finalLayout=VK_IMAGE_LAYOUT_PRESENT_SRC_KHR};
    VkAttachmentReference ref={0,VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL};
    VkSubpassDescription sub={.pipelineBindPoint=VK_PIPELINE_BIND_POINT_GRAPHICS,
        .colorAttachmentCount=1,.pColorAttachments=&ref};
    VkSubpassDependency dep={.srcSubpass=VK_SUBPASS_EXTERNAL,.dstSubpass=0,
        .srcStageMask=VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT,
        .dstStageMask=VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT,
        .dstAccessMask=VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT};
    VkRenderPassCreateInfo rp={.sType=VK_STRUCTURE_TYPE_RENDER_PASS_CREATE_INFO,
        .attachmentCount=1,.pAttachments=&attachment,.subpassCount=1,.pSubpasses=&sub,
        .dependencyCount=1,.pDependencies=&dep};
    CHECK(vkCreateRenderPass(v,&rp,NULL,&d.pass));
    VkFramebufferCreateInfo fb={.sType=VK_STRUCTURE_TYPE_FRAMEBUFFER_CREATE_INFO,.renderPass=d.pass,
        .width=size.width,.height=size.height,.layers=1,.attachmentCount=1,.pAttachments=&d.target};
    CHECK(vkCreateFramebuffer(v,&fb,NULL,&d.framebuffer));
    VkShaderModuleCreateInfo sm={.sType=VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,.pCode=vert,.codeSize=sizeof vert};
    CHECK(vkCreateShaderModule(v,&sm,NULL,&d.vs));
    sm.pCode=frag; sm.codeSize=sizeof frag;
    CHECK(vkCreateShaderModule(v,&sm,NULL,&d.fs));
    VkPipelineShaderStageCreateInfo stages[2]={
        {.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,.stage=VK_SHADER_STAGE_VERTEX_BIT,.module=d.vs,.pName="main"},
        {.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,.stage=VK_SHADER_STAGE_FRAGMENT_BIT,.module=d.fs,.pName="main"}};
    VkPipelineLayoutCreateInfo layout={.sType=VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
    CHECK(vkCreatePipelineLayout(v,&layout,NULL,&d.layout));
    VkPipelineVertexInputStateCreateInfo vi={.sType=VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO};
    VkPipelineInputAssemblyStateCreateInfo ia={.sType=VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO,.topology=VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST};
    VkViewport viewport={0,0,size.width,size.height,0,1};
    VkRect2D area={{0,0},size};
    VkPipelineViewportStateCreateInfo vp={.sType=VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO,
        .viewportCount=1,.pViewports=&viewport,.scissorCount=1,.pScissors=&area};
    VkPipelineRasterizationStateCreateInfo rs={.sType=VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO,.lineWidth=1};
    VkPipelineMultisampleStateCreateInfo ms={.sType=VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO,.rasterizationSamples=VK_SAMPLE_COUNT_1_BIT};
    VkPipelineColorBlendAttachmentState mask={.colorWriteMask=15};
    VkPipelineColorBlendStateCreateInfo blend={.sType=VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO,.attachmentCount=1,.pAttachments=&mask};
    VkGraphicsPipelineCreateInfo pci={.sType=VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO,
        .stageCount=2,.pStages=stages,.pVertexInputState=&vi,.pInputAssemblyState=&ia,.pViewportState=&vp,
        .pRasterizationState=&rs,.pMultisampleState=&ms,.pColorBlendState=&blend,.layout=d.layout,.renderPass=d.pass};
    CHECK(vkCreateGraphicsPipelines(v,VK_NULL_HANDLE,1,&pci,NULL,&d.pipe));
    VkCommandPoolCreateInfo pool={.sType=VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,.queueFamilyIndex=family};
    CHECK(vkCreateCommandPool(v,&pool,NULL,&d.pool));
    VkCommandBuffer cmd;
    VkCommandBufferAllocateInfo ca={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,.commandPool=d.pool,.commandBufferCount=1};
    CHECK(vkAllocateCommandBuffers(v,&ca,&cmd));
    VkCommandBufferBeginInfo bi={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
    CHECK(vkBeginCommandBuffer(cmd,&bi));
    VkRenderPassBeginInfo begin={.sType=VK_STRUCTURE_TYPE_RENDER_PASS_BEGIN_INFO,.renderPass=d.pass,
        .framebuffer=d.framebuffer,.renderArea=area};
    vkCmdBeginRenderPass(cmd,&begin,VK_SUBPASS_CONTENTS_INLINE);
    vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_GRAPHICS,d.pipe);
    vkCmdDraw(cmd,3,1,0,0);
    vkCmdEndRenderPass(cmd);
    CHECK(vkEndCommandBuffer(cmd));
    VkPipelineStageFlags wait=VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT;
    VkSubmitInfo submit={.sType=VK_STRUCTURE_TYPE_SUBMIT_INFO,.waitSemaphoreCount=1,
        .pWaitSemaphores=&d.available,.pWaitDstStageMask=&wait,.commandBufferCount=1,.pCommandBuffers=&cmd,
        .signalSemaphoreCount=1,.pSignalSemaphores=&d.ready};
    CHECK(vkQueueSubmit(q,1,&submit,VK_NULL_HANDLE));
    VkPresentInfoKHR pi={.sType=VK_STRUCTURE_TYPE_PRESENT_INFO_KHR,.waitSemaphoreCount=1,
        .pWaitSemaphores=&d.ready,.swapchainCount=1,.pSwapchains=&d.chain,.pImageIndices=&index};
    CHECK(vkQueuePresentKHR(q,&pi));
    CHECK(vkQueueWaitIdle(q));
    snprintf(reply,160,"OK %u × %u",size.width,size.height);
    return;
failed:
    close_display();
}

JNIEXPORT jstring JNICALL Java_com_poiopro_orinative_MainActivity_present(JNIEnv *env,jclass type,jobject surface) {
    char reply[160]={0};
    if(!surface) {close_display(); return NULL;}
    present(env,surface,reply);
    return (*env)->NewStringUTF(env,reply);
}
