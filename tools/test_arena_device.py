"""Test the real release semantics on the authorized Poco using synthetic bytes."""
from phone_test import device
from build import CC,ROOT
import subprocess,tempfile,uuid
from pathlib import Path
src=r"""
#include "android/arena_cache.h"
#include <assert.h>
int main(int argc,char **argv){
    size_t page=sysconf(_SC_PAGESIZE);
    size_t n=64*1024*1024;
    unsigned char *p=mmap(0,n+page,3,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    assert(p!=MAP_FAILED && argc==2);
    assert(!back_arena(p,n,NULL));
    assert(back_arena(p,n,argv[1]));
    for(unsigned i=0;i<n;i+=page)p[i]=0xab;
    p[n]=0xcc;
    assert(!madvise(p,n,MADV_DONTNEED));
    for(unsigned i=0;i<n;i+=page)assert(p[i]==0xab);
    int discard=zero_pages((uintptr_t)p+page,(uintptr_t)p+n-page);
    if(!discard)memset(p+page,0,n-2*page);
    for(unsigned i=page;i<n-page;i+=page)assert(!p[i]);
    assert(p[0]==0xab && p[n-page]==0xab && p[n]==0xcc);
    assert(!zero_pages((uintptr_t)p+n-page,(uintptr_t)p+n+page));
    assert(zero_pages((uintptr_t)p+n,(uintptr_t)p+n+page)&&!p[n]);
    munmap(p,n+page);
    printf("Passed: 64 MiB, page %zu, shared discard %d, persistence, guards, anonymous tail\n",page,discard);
}
"""
with tempfile.TemporaryDirectory() as folder:
    c=Path(folder)/"test.c"
    c.write_text(src,encoding="ascii")
    exe=c.with_suffix("")
    subprocess.run([*CC,"-I",ROOT,c,"-o",exe],check=True)
    phone,info=device()
    if info["model"]!="2311DRK48I": raise SystemExit("Unexpected device")
    target="/data/local/tmp/ori-arena-test-"+uuid.uuid4().hex
    phone("shell","mkdir","-m","700",target)
    try:
        phone("push",exe,target+"/probe")
        phone("shell","chmod","700",target+"/probe")
        print(phone("shell",target+"/probe",target))
    finally:
        phone("shell","rm","-f",target+"/probe")
        phone("shell","rmdir",target)
