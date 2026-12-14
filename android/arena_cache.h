#pragma once
#include <sys/mman.h>
#include <sys/statvfs.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>

// Only overlay storage inside our own anonymous allocation. Keep an anonymous
// tail for large requests. No data survives termination of this process.
static uintptr_t cache_lo,cache_hi;
static int back_arena(void *arena,size_t bytes,const char *dir){
    if(!dir || dir[0]!='/' || !arena || !bytes || cache_hi)return 0;
    struct statvfs v;
    if(statvfs(dir,&v) || (uint64_t)v.f_bavail*v.f_frsize<bytes+(4ull<<30))return 0;
    char path[512];
    int len=snprintf(path,sizeof path,"%s/ori-arena-XXXXXX",dir);
    if(len<0 || (size_t)len>=sizeof path)return 0;
    int fd=mkstemp(path);
    if(fd<0)return 0;
    if(unlink(path) || fcntl(fd,F_SETFD,FD_CLOEXEC)<0 || posix_fallocate(fd,0,bytes)){
        close(fd);
        return 0;
    }
    void *result=mmap(arena,bytes,PROT_READ|PROT_WRITE,MAP_SHARED|MAP_FIXED,fd,0);
    close(fd);
    if(result==MAP_FAILED)return 0;
    cache_lo=(uintptr_t)arena;
    cache_hi=cache_lo+bytes;
    return 1;
}
static int zero_pages(uintptr_t lo,uintptr_t hi){
    if(hi<=cache_lo || lo>=cache_hi)
        return madvise((void *)lo,hi-lo,MADV_DONTNEED)==0;
    if(lo<cache_lo || hi>cache_hi)return 0;
    // DONTNEED alone would keep old data in a shared file. REMOVE also
    // clears the file range. A failed discard requires explicit zero-fill.
    return madvise((void *)lo,hi-lo,MADV_REMOVE)==0;
}
