#pragma once
// Caller has validated dimensions, pitch, address arithmetic and non-overlap.
// No guest code, TLS, graphics API or mutable decoder state in background jobs.
#include <stdint.h>
#ifdef ORI_BC7_THREADS
#include <pthread.h>
#endif

typedef struct {
    const unsigned char *src;
    unsigned char *dst;
    unsigned width, pitch, begin, end;
} Bc7Rows;

static inline void bc7_decode_rows(const Bc7Rows *job) {
    const unsigned char *src=job->src+16ull*job->width*job->begin;
    for (unsigned y=job->begin;y<job->end;y++) {
        unsigned char *row=job->dst+16ull*job->pitch*y;
        for (unsigned x=0;x<job->width;x++,src+=16) {
            unsigned long long bits[2];
            __builtin_memcpy(bits,src,sizeof bits);
            bcdec_bc7(bits,row+16*x,4*job->pitch);
        }
    }
}

#ifdef ORI_BC7_THREADS
static void *bc7_background(void *p) {
    bc7_decode_rows((const Bc7Rows *)p);
    return NULL;
}

// At most two additional threads. On failure the caller finishes unclaimed rows.
// All readers and writers finish before returning the buffer to the Unity caller.
static unsigned bc7_run(const Bc7Rows *image,unsigned lanes) {
    unsigned h=image->end;
    if (lanes<2 || lanes>3 || h<lanes || image->begin || (uint64_t)image->width*h<65536) {
        bc7_decode_rows(image);
        return 1;
    }
    Bc7Rows jobs[2],local=*image;
    pthread_t threads[2];
    unsigned started=0;
    for (unsigned i=0;i+1<lanes;i++) {
        jobs[i]=local;
        jobs[i].end=h*(i+1)/lanes;
        if (pthread_create(&threads[i],NULL,bc7_background,&jobs[i])!=0) break;
        local.begin=jobs[i].end;
        started++;
    }
    bc7_decode_rows(&local);
    for (unsigned i=0;i<started;i++) {
        // A failed join would leave the lifetime of 'jobs' and the buffers unsafe.
        if (pthread_join(threads[i],NULL)!=0) __builtin_trap();
    }
    return 1+started;
}
#endif
