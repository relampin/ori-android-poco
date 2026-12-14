#pragma once
// The Android mapping stays intact. Hint away old, read-only, file-backed
// pages after ReadFile copied the requested bytes into the guest's buffer.
// 4 MiB tiles align on both 4 KiB and 16 KiB Android page configurations.
enum { TILE_SIZE=4*1024*1024, TILES=16 };
// MADV_DONTNEED would silently restore the original metadata of a private mapping.
// A 1024-bit map covers all 4 MiB tiles of a 32-bit file offset.
typedef struct { unsigned tile[TILES], modified[32]; } SceneWindow;
static SceneWindow windows_by_scene[SCENE_COUNT];

static inline void preserve_scene_tile(unsigned id,unsigned offset){
    unsigned tile=offset/TILE_SIZE;
    windows_by_scene[id].modified[tile/32]|=1u<<(tile%32);
}

void scene_consumed(unsigned id,const unsigned char *start,unsigned length){
    if(id>=SCENE_COUNT || !length || scene_sizes[id]<128u*1024*1024 || !scene_inputs[id])return;
    uintptr_t base=(uintptr_t)scene_inputs[id],offset=(uintptr_t)start-base;
    if(offset>=scene_sizes[id] || length>scene_sizes[id]-offset)return;
    unsigned *recent=windows_by_scene[id].tile;
    unsigned last=(offset+length-1)/TILE_SIZE+1;
    for(unsigned next=offset/TILE_SIZE+1;next<=last;next++){
        unsigned value=next;
        for(unsigned i=0;i<TILES;i++){
            unsigned old=recent[i];
            recent[i]=value;
            value=old;
            if(!old || old==next)break;
        }
        if(value && value!=next){
            unsigned tile=value-1;
            if(windows_by_scene[id].modified[tile/32]&(1u<<(tile%32)))continue;
            size_t first=(size_t)tile*TILE_SIZE;
            size_t bytes=scene_sizes[id]-first;
            if(bytes>TILE_SIZE)bytes=TILE_SIZE;
            // A rejected hint has no effect on the guest's read or file cursor.
            (void)madvise((void*)(base+first),bytes,MADV_DONTNEED);
        }
    }
}
