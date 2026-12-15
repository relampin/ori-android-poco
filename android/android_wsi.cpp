// Use ANativeWindow handles as DXVK Native's HWND and a single Android display.
#include <android/native_window.h>
#include "dxvk/dxvk_platform_exts.h"
#include "wsi/wsi_presenter.h"
#include "wsi/wsi_monitor.h"
#include "wsi/wsi_window.h"
#ifndef VK_VERSION_1_3
using VkFormatFeatureFlags2=uint64_t;
#endif
#include <vulkan/vulkan_android.h>
#include <cwchar>
#include <cstdlib>
namespace dxvk {
DxvkPlatformExts DxvkPlatformExts::s_instance;
std::string_view DxvkPlatformExts::getName(){return "Android WSI";}
DxvkNameSet DxvkPlatformExts::getInstanceExtensions(){
    DxvkNameSet s;
    s.add("VK_KHR_surface");
    s.add("VK_KHR_android_surface");
    return s;
}
DxvkNameSet DxvkPlatformExts::getDeviceExtensions(uint32_t){return DxvkNameSet();}
void DxvkPlatformExts::initInstanceExtensions(){}
void DxvkPlatformExts::initDeviceExtensions(const DxvkInstance*){}
}
namespace dxvk::wsi {
static auto window(HWND w){return reinterpret_cast<ANativeWindow*>(w);}
HMONITOR getDefaultMonitor(){return reinterpret_cast<HMONITOR>(uintptr_t(1));}
HMONITOR enumMonitors(uint32_t i){return i?nullptr:getDefaultMonitor();}
bool getDisplayName(HMONITOR m,WCHAR (&name)[32]){
    if(m!=getDefaultMonitor()) return false;
    std::wcscpy(name,L"\\\\.\\DISPLAY1");
    return true;
}
bool getDesktopCoordinates(HMONITOR m,RECT *r){
    if(!r||m!=getDefaultMonitor()) return false;
    const bool fhd=std::getenv("ORI_FHD")!=nullptr;
    *r={0,0,fhd?1920:1280,fhd?1080:720}; return true;
}
bool getDisplayMode(HMONITOR m,uint32_t i,WsiMode *mode){
    if(m!=getDefaultMonitor()||i||!mode) return false;
    const bool fhd=std::getenv("ORI_FHD")!=nullptr;
    *mode={fhd?1920u:1280u,fhd?1080u:720u,{60,1},32,false}; return true;
}
bool getCurrentDisplayMode(HMONITOR m,WsiMode *mode){return getDisplayMode(m,0,mode);}
bool getDesktopDisplayMode(HMONITOR m,WsiMode *mode){return getDisplayMode(m,0,mode);}
void getWindowSize(HWND w,uint32_t *x,uint32_t *y){
    if(x) *x=w?ANativeWindow_getWidth(window(w)):0;
    if(y) *y=w?ANativeWindow_getHeight(window(w)):0;
}
void resizeWindow(HWND w,DxvkWindowState*,uint32_t x,uint32_t y){
    if(w && x && y) ANativeWindow_setBuffersGeometry(window(w),x,y,0);
}
bool setWindowMode(HMONITOR m,HWND w,const WsiMode *mode,bool){
    return w && mode && m==getDefaultMonitor() &&
        !ANativeWindow_setBuffersGeometry(window(w),mode->width,mode->height,0);
}
bool enterFullscreenMode(HMONITOR m,HWND w,DxvkWindowState*,bool){return w&&m==getDefaultMonitor();}
bool leaveFullscreenMode(HWND w,DxvkWindowState*){return w&&!ANativeWindow_setBuffersGeometry(window(w),0,0,0);}
bool restoreDisplayMode(HMONITOR m){return m==getDefaultMonitor();}
HMONITOR getWindowMonitor(HWND w){return w?getDefaultMonitor():nullptr;}
bool isWindow(HWND w){return w && ANativeWindow_getWidth(window(w))>0;}
VkResult createSurface(HWND w,const Rc<vk::InstanceFn>& vki,VkSurfaceKHR *surface){
    if(!w) return VK_ERROR_NATIVE_WINDOW_IN_USE_KHR;
    VkAndroidSurfaceCreateInfoKHR info={VK_STRUCTURE_TYPE_ANDROID_SURFACE_CREATE_INFO_KHR};
    info.window=window(w);
    return vkCreateAndroidSurfaceKHR(vki->instance(),&info,nullptr,surface);
}
}
