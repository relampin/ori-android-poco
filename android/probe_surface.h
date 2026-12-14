#pragma once
// A frame queue for command-line runs. No access to the system display.
#include <media/NdkImageReader.h>
#include <android/hardware_buffer.h>
#include <unistd.h>
static AImageReader *reader;
static ANativeWindow *queue_window;
static unsigned frame_count,frame_pixel,frames_varied,frames_lit;
static void take_frame(void *unused,AImageReader *r) {
    AImage *image=NULL;
    if(AImageReader_acquireLatestImage(r,&image)!=AMEDIA_OK || !image) return;
    uint8_t *pixels=NULL;
    int length=0;
    if(AImage_getPlaneData(image,0,&pixels,&length)==AMEDIA_OK && pixels && length>=4) {
        uint32_t first;
        memcpy(&first,pixels,4);
        int32_t width=0,height=0,row=0,step=0;
        AImage_getWidth(image,&width);AImage_getHeight(image,&height);
        AImage_getPlaneRowStride(image,0,&row);AImage_getPlanePixelStride(image,0,&step);
        unsigned lit=0,varied=0;
        for(int y=0;y<height;y+=height/18+1) for(int x=0;x<width;x+=width/32+1){
            int64_t at=(int64_t)y*row+(int64_t)x*step;
            if(at<0 || at+4>length) continue;
            uint32_t px;memcpy(&px,pixels+at,4);
            lit|=px&0x00ffffffu; varied|=(first^px)&0x00ffffffu;
        }
        __atomic_add_fetch(&frames_lit,!!lit,__ATOMIC_RELEASE);
        __atomic_add_fetch(&frames_varied,!!varied,__ATOMIC_RELEASE);
        __atomic_store_n(&frame_pixel,first,__ATOMIC_RELEASE);
        __atomic_add_fetch(&frame_count,1,__ATOMIC_RELEASE);
    }
    AImage_delete(image);
}
static void close_queue(void) {
    if(reader) AImageReader_delete(reader);
    reader=NULL;
    queue_window=NULL;
}
void *guest_surface(unsigned w,unsigned h) {
    if(queue_window) return queue_window;
    if(w>4096 || h>4096) return NULL;
    if(AImageReader_newWithUsage(w?w:1280,h?h:720,AIMAGE_FORMAT_RGBA_8888,
        AHARDWAREBUFFER_USAGE_CPU_READ_OFTEN,4,&reader)!=AMEDIA_OK) return NULL;
    AImageReader_ImageListener cb={NULL,take_frame};
    if(AImageReader_setImageListener(reader,&cb)!=AMEDIA_OK ||
       AImageReader_getWindow(reader,&queue_window)!=AMEDIA_OK) close_queue();
    return queue_window;
}
