#pragma once
// Part of surface.c. Run only in an explicit 720p trial after the validated
// 426 + 610 play path has started. Keep startup and the launcher unchanged.
#include "scene_cache.h"
#include "scheduler.h"
#include <inttypes.h>
unsigned ori_async_scene;
static struct {
    unsigned requested, flags, timing, active, owns_pool;
    uint64_t sent, sent_misses;
} resources;

void ori_scene_copy(void *dst,const unsigned char *src,unsigned n,unsigned left){
    scene_copy(dst,src,n,left);
}

static void resource_configure(void){
    const char *mode=getenv("ORI_RESOURCES"), *logic=getenv("ORI_LOGIC");
    if(!mode || !logic || strcmp(logic,"logicsteady") || getenv("ORI_STREAM_HINTS") ||
       getenv("ORI_NATIVE_JOBS") || getenv("ORI_PARALLEL_BC7") || getenv("ORI_WORKER_COST"))return;
    if(!strcmp(mode,"read"))resources.flags=1;
    else if(!strcmp(mode,"bc7"))resources.flags=2;
    else if(!strcmp(mode,"both"))resources.flags=3;
    else if(strcmp(mode,"base"))return;
    const char *timing=getenv("ORI_RESOURCE_TIMING");
    resources.timing=timing && !strcmp(timing,"1");
    resources.requested=1;
}

static void resource_frame(unsigned frame,int level,unsigned steady){
    if(!resources.requested)return;
    if(level!=299 || !steady){
        if(resources.active){
            __android_log_print(ANDROID_LOG_INFO,"OriNative","ResourcesOff frame=%u level=%d",frame,level);
            ori_async_scene=ori_texture_lanes=ori_texture_trial=0;
            resources.requested=resources.active=0;
            // The worker finishes any immutable read already submitted.
            // Joining and releasing buffers waits until display teardown.
        }
        return;
    }
    if(!resources.active){
        resources.active=1;
        if(resources.flags&1)ori_async_scene=scene_cache_start();
        if(resources.flags&2){
            resources.owns_pool=1;
            ori_texture_lanes=ori_jobs_start(8);
        }
        ori_texture_trial=resources.timing?2:1;
        __android_log_print(ANDROID_LOG_INFO,"OriNative",
            "ResourcesOn frame=%u mode=%u reader=%u lanes=%u timing=%u",
            frame,resources.flags,ori_async_scene,ori_texture_lanes,resources.timing);
    }
    if(resources.timing && ori_async_scene &&
       (resources.sent!=cache.served || resources.sent_misses!=cache.missed)){
        __android_log_print(ANDROID_LOG_INFO,"OriNative",
            "SceneCache frame=%u queued=%" PRIu64 " bytes=%" PRIu64 " hits=%" PRIu64
            " served=%" PRIu64 " direct=%" PRIu64 " busy=%" PRIu64,
            frame,cache.issued,cache.issued_bytes,cache.hits,cache.served,cache.missed,cache.busy);
        resources.sent=cache.served;
        resources.sent_misses=cache.missed;
    }
}

static void resource_stop(void){
    scene_cache_stop();
    if(resources.owns_pool){
        ori_jobs_stop();
        ori_texture_lanes=0;
    }
    ori_async_scene=ori_texture_trial=0;
    memset(&resources,0,sizeof resources);
}
