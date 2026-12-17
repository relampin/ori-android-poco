#define _GNU_SOURCE
#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include "../android/managed/stream_hints.h"

int main(void){
    alarm(15);
    for(unsigned page=4096;page<=16384;page*=4){
        assert(!hint_span(UINTPTR_MAX-11,100,page).size);
        assert(!hint_span(4097,page-1,page).size);
        for(unsigned offset=0;offset<2*page;offset+=13){
            for(unsigned size=0;size<2*HINT_BYTES;size+=6731){
                SceneHint h=hint_span(1000001+offset,size,page);
                if(!h.size)continue;
                assert(h.page>=1000001+offset && h.page+h.size<=1000001+offset+size);
                assert(h.size<=HINT_BYTES && !((h.page|h.size)%(uintptr_t)page));
            }
        }
    }
    size_t bytes=8*HINT_BYTES;
    unsigned char *data=mmap(NULL,bytes,PROT_WRITE|PROT_READ,MAP_ANONYMOUS|MAP_PRIVATE,-1,0);
    assert(data!=MAP_FAILED);
    memset(data,0x39,bytes);
    assert(!mprotect(data,bytes,PROT_READ));
    for(int cycle=0;cycle<30;cycle++){
        assert(start_hints());
        for(unsigned i=0;i<bytes;i+=32768)offer_hint((uintptr_t)(data+i),bytes-i);
        if(!cycle){
            for(int i=0;i<100 && !hints.success;i++)usleep(1000);
            assert(hints.success);
        }
        stop_hints();
        assert(!hint_page && !hints.failed);
    }
    for(size_t i=0;i<bytes;i++)assert(data[i]==0x39);
    assert(!munmap(data,bytes));
    puts("bounds=4096,16384 protected=ok shutdown=30");
}
