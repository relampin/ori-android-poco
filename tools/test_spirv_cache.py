"""Check the isolated trial shader store, without modifying the pinned checkout."""
import ast, hashlib, subprocess, tempfile
from pathlib import Path

base=Path(__file__).resolve().parents[1]
dx=base/".local/dxvk-native"
src=dx/"src"
ndk=base/".local/android-ndk-r27d/toolchains/llvm/prebuilt/windows-x86_64/bin"
header=base/"android/dx/spirv_cache.h"

def generated():
    # The DX build driver has top-level side effects. Run only its pure transform.
    mod=ast.parse((base/"tools/dx_android.py").read_text(encoding="utf8"))
    mod.body=[node for node in mod.body if isinstance(node,ast.FunctionDef) and node.name=="paged_spirv"]
    env={"hashlib":hashlib}
    exec(compile(mod,"dx_android.py","exec"),env)
    return env["paged_spirv"]((src/"spirv/spirv_compression.cpp").read_text(encoding="utf8"))

def check_android():
    flags=["--target=aarch64-linux-android28","-std=c++17","-fPIC","-O1","-DNOMINMAX","-DDXVK_NATIVE","-DDXVK_PLATFORM_LINUX","-DDXVK_WSI_ANDROID","-Wno-ignored-attributes","-Wno-deprecated-declarations","-Wno-non-c-typedef-for-linkage","-Wno-missing-braces"]
    for d in (base/"build/dx-android/gen",base/"android/dx",src,src/"util",dx/"include",dx/"include/native",dx/"include/native/windows",dx/"include/native/directx",src/"spirv"):
        flags+=["-I",d]
    data=generated()+'\nstatic_assert(sizeof(dxvk::SpirvCompressedBuffer)==56);'
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([ndk/"clang++.exe",*flags,"-x","c++","-","-c","-o",Path(tmp)/"check.o"],input=data,text=True,check=True)
    print("Compiled the paged shader implementation for Android ARM64. Shader ABI remains 56 bytes.")

# The fixture uses DXVK's own SPIR-V compression and decompression. Only
# allocation, file I/O, and OS synchronization are simulated in Unicorn.
prelude=r'''
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <cstdlib>

extern "C" {
int io, account, attempts, accesses, broken, writes, reads, scalar;
size_t used, peak;
unsigned char buffer[1<<20];
uint8_t allocMem[1<<22] __attribute__((aligned(16)));
int err;
int* __errno(){return &err;}
void* memcpy(void* d,const void* s,size_t n){
    while(n--)((char*)d)[n]=((const char*)s)[n];
    return d;
}
void* memmove(void* d,const void* s,size_t n){
    if(d>=s)return memcpy(d,s,n);
    for(size_t i=0;i<n;i++)((char*)d)[i]=((const char*)s)[i];
    return d;
}
int memcmp(const void* d,const void* s,size_t n){
    for(size_t i=0;i<n;i++)if(((const char*)d)[i]!=((const char*)s)[i])return 1;
    return 0;
}
void* memset(void* d,int s,size_t n){
    while(n--)((char*)d)[n]=s;
    return d;
}
int __cxa_atexit(void(*)(void*),void*,void*){return 0;}
void* __dso_handle;
void abort(){__builtin_trap();}
}
void* operator new(size_t n){
    size_t size=((n+15)&~size_t(15))+16;
    if(size+used>sizeof(allocMem))__builtin_trap();
    size_t* p=(size_t*)(allocMem+used);used+=size;*p=n;
    account+=n;
    if(size_t(account)>peak)peak=account;
    return p+2;
}
void operator delete(void* p) noexcept{if(p)account-=((size_t*)p)[-2];}
void operator delete(void* p,size_t) noexcept {::operator delete(p);}
#include <mutex>
namespace std {inline namespace __ndk1 {
    void __libcpp_verbose_abort(const char*,...){__builtin_trap();}
    void mutex::lock(){}
    void mutex::unlock() noexcept {}
    mutex::~mutex() noexcept {}
}}
'''
io=r'''
extern "C" {
char* getenv(const char*){return io==1?nullptr:(char*)"/private/app";}
int open(const char*,int,...){return 1;}
int openat(int,const char*,int,...){return 2;}
int close(int){return 0;}
int unlinkat(int,const char*,int){return 0;}
uid_t geteuid(){return 42;}
pid_t getpid(){return 123;}
int snprintf(char*,size_t,const char*,...){return 0;}
int fstat(int,struct stat* s){s->st_mode=0700;s->st_uid=42;return 0;}
int fstatvfs(int,struct statvfs* s){s->f_frsize=4096;s->f_bavail=io==2?100:1000000;return 0;}
ssize_t pwrite(int,const void* p,size_t n,off_t pos){
    ++scalar;
    if(io==3){err=EIO;return -1;}
    if(n>173)n=173;
    if(pos+n>sizeof(buffer))return -1;
    memcpy(buffer+pos,p,n);
    if(size_t(accesses)<pos+n)accesses=pos+n;
    return n;
}
ssize_t pwritev(int,const struct iovec* parts,int count,off_t pos){
    ++writes;
    if(count!=2)__builtin_trap();
    if(io==3){err=EIO;return -1;}
    if(io==10){err=ENOSYS;return -1;}
    if(!io && !attempts++){err=EINTR;return -1;}
    size_t a=parts[0].iov_len,b=parts[1].iov_len;
    if(io==0 && a>73){a=73;b=0;}
    if(io==8 && b>117)b=117;
    if(pos+a+b>sizeof(buffer))return -1;
    memcpy(buffer+pos,parts[0].iov_base,a);
    memcpy(buffer+pos+a,parts[1].iov_base,b);
    if(size_t(accesses)<pos+a+b)accesses=pos+a+b;
    return a+b;
}
ssize_t pread(int,void* p,size_t n,off_t pos){
    ++reads;
    if(io==4)return 0;
    if(io==0 && n>135)n=135;
    if(pos+n>size_t(accesses))return -1;
    memcpy(p,buffer+pos,n);
    if(io==5)((char*)p)[0]^=1;
    return n;
}
}
'''
main=r'''
namespace dxvk {
  SpirvCodeBuffer::SpirvCodeBuffer(uint32_t size):m_code(size),m_ptr(size){}
  SpirvCodeBuffer::~SpirvCodeBuffer(){}
}
extern "C" int test(int mode){
    io=mode;
    using namespace dxvk;
    if(mode==11){
        // The mask alone crosses the 32 KiB scratch boundary. Check both
        // the split point and the tail of the last readback chunk.
        SpirvCodeBuffer big(135169);
        for(uint32_t i=0;i<big.dwords();i++)big.data()[i]=i*11637u;
        int start=account;
        SpirvCompressedBuffer saved(big);
        if(account-start!=24 || reads<3 || writes!=1)return 20;
        if(memcmp(big.data(),saved.decompress().data(),big.size()))return 21;
        return 0;
    }
    SpirvCodeBuffer a(4097), b(2051), empty(0), tiny(32);
    for(uint32_t i=0;i<a.dwords();i++)a.data()[i]=i*1337u >> ((i&3)*7);
    for(uint32_t i=0;i<b.dwords();i++)b.data()[i]=0xabcdefu^(i*735u);
    int was=account;
    SpirvCompressedBuffer first(a);
    if(mode==12)io=5;
    SpirvCompressedBuffer second(b);
    if(mode==12)io=9;
    if(mode==9 && (writes!=2 || reads!=2 || scalar || account-was!=48))return 22;
    if(mode==10 && !scalar)return 23;
    if(mode==0 && (account-was!=48 || !accesses))return 1;
    if(mode>=1 && mode<=5 && account-was<1024)return 2;
    SpirvCompressedBuffer third(tiny),fourth(empty);
    if(fourth.decompress().dwords()!=0)return 3;
    if(memcmp(third.decompress().data(),tiny.data(),tiny.size()))return 4;
    if(memcmp(second.decompress().data(),b.data(),b.size()))return 5;
    if(mode==6)buffer[5]^=1;
    if(mode==7)io=4;
    auto result=first.decompress();
    if(mode==6 || mode==7)return broken && !result.dwords()?0:6;
    if(memcmp(result.data(),a.data(),a.size()))return 7;
    if(memcmp(second.decompress().data(),b.data(),b.size()))return 8;
    if(mode>=1 && mode<=5 || mode==12){
        // The failed records must stay in RAM. Only the next eligible
        // retry may append to the file. Previously paged data stays valid.
        io=9;
        uint64_t old=ori::oriCachedShaderBytes();
        ori::Words mask(10,0),body(220,77);
        for(int i=0;i<(mode==12?63:62);i++)
            if(ori::shaderPages().store(mask,body))return 24;
        if(!ori::shaderPages().store(mask,body) || mask[0]!=old)return 25;
        if(ori::oriCachedShaderBytes()!=old+230*8)return 26;
        if(memcmp(first.decompress().data(),a.data(),a.size()))return 27;
        if(memcmp(second.decompress().data(),b.data(),b.size()))return 28;
    }
    return 0;
}
'''

def exercise():
    import lief,re
    from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM
    from unicorn.arm64_const import UC_ARM64_REG_LR,UC_ARM64_REG_SP,UC_ARM64_REG_X0,UC_ARM64_REG_PC
    data=generated().replace('#include "spirv_cache.h"',header.read_text(encoding="utf8"))
    data=prelude+data.replace("#pragma once","")+io+main
    # The freestanding fixture has no exception runtime. Only here, route
    # production error exits into a flag and unwind at the caller instead.
    data=re.sub(r'throw DxvkError\("[^"]+"\);',r'{broken=1; return {};}',data)
    data=data.replace("maskData = page.data();","if (broken) return SpirvCodeBuffer(0); maskData = page.data();")
    flags=["--target=aarch64-linux-android28","-std=c++17","-O2","-ffreestanding","-ffunction-sections","-fdata-sections","-fno-stack-protector","-fno-threadsafe-statics","-fno-exceptions","-fno-rtti","-nostdlib","-static","-Wl,-e,test","-Wl,--gc-sections","-Wl,--image-base=0x4000000","-DNOMINMAX","-DDXVK_NATIVE","-DDXVK_PLATFORM_LINUX","-DDXVK_WSI_ANDROID","-Wno-ignored-attributes","-Wno-deprecated-declarations","-Wno-non-c-typedef-for-linkage","-Wno-missing-braces"]
    for d in (base/"build/dx-android/gen",base/"android/dx",src,src/"util",dx/"include",dx/"include/native",dx/"include/native/windows",dx/"include/native/directx",src/"spirv"):
        flags+=["-I",d]
    with tempfile.TemporaryDirectory() as tmp:
        binary=Path(tmp)/"check"
        subprocess.run([ndk/"clang++.exe",*flags,"-x","c++","-","-o",binary],input=data,text=True,check=True)
        elf=lief.parse(str(binary))
        cases=["paged with short I/O and EINTR", "missing directory", "low space", "write failure",
               "readback EOF", "readback mismatch", "corrupted record", "truncated record",
               "short write inside second vector", "single write per shader", "scalar fallback",
               "multi-chunk verification", "recovery preserving earlier records"]
        for mode,name in enumerate(cases):
            uc=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
            uc.mem_map(0x4000000,0xa00000)
            for segment in elf.segments:
                if segment.type==lief.ELF.Segment.TYPE.LOAD:
                    uc.mem_write(segment.virtual_address,bytes(segment.content))
            stop=0x49f0000
            uc.reg_write(UC_ARM64_REG_SP,stop-4096)
            uc.reg_write(UC_ARM64_REG_LR,stop)
            uc.reg_write(UC_ARM64_REG_X0,mode)
            uc.emu_start(elf.get_symbol("test").value,stop,count=120000000 if mode==11 else 20000000)
            assert uc.reg_read(UC_ARM64_REG_PC)==stop
            assert uc.reg_read(UC_ARM64_REG_X0)==0,(mode,uc.reg_read(UC_ARM64_REG_X0))
            print(name, "passed")

if __name__=="__main__":
    check_android()
    exercise()
