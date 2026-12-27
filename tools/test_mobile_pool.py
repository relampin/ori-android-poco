"""Run the Android allocator policy on ARM64 with synthetic chunks and counters."""
from pathlib import Path
import subprocess,tempfile
from build import ROOT,BIN,LOCAL
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_PC,UC_ARM64_REG_SP,UC_ARM64_REG_LR,UC_ARM64_REG_X0
import lief

memory=(LOCAL/"dxvk-native/src/dxvk/dxvk_memory.h").read_text()
query=memory[memory.index("    VkDeviceSize oriIdleBytes()"):]
query=query[:query.index("\n    }")+6]
from mobile_pool import generate
import sys
compact = "--compact-pool" in sys.argv
generated=generate((LOCAL/"dxvk-native/src/dxvk/dxvk_memory.cpp").read_text(encoding="utf8"),compact=compact)
policy=generated[generated.index("const bool smallPool ="):generated.index("if (!memTypeId) __android_log_print")]
fixture=r"""
#include "pool_watch.h"
using VkDeviceSize = uint64_t;
namespace std {
    static unsigned mask;
    static int strcmp(const char* a,const char* b){
        while(*a && *a==*b){++a;++b;}
        return *a-*b;
    }
    static const char *getenv(const char* key){
        if(key[4]=='R')return mask&8 ? (mask&16 ? "base" : "bc7") : nullptr;
        unsigned flag=key[4]=='P'?1:(key[7]=='_'?4:2);
        return mask & flag ? "1" : nullptr;
    }
}
static VkDeviceSize choose(unsigned mask){
    std::mask=mask;
    POLICY
    return chunkSize;
}
struct Block {
    struct { uint64_t memSize; } m_memory;
    struct Free {
        struct Slice { uint64_t offset,length; } first;
        int n;
        int size()const{return n;}
        const Slice& operator[](int)const{return first;}
    } m_freeList;
    QUERY
};
struct List {
    Block *p[4];
    int n;
    int size(){return n;}
    Block** begin(){return p;}
    Block** end(){return p+n;}
    void erase(Block **ptr){
        ori_pool::release((*ptr)->m_memory.memSize);
        for(;ptr+1<end();ptr++)*ptr=ptr[1];
        n--;
    }
};
extern "C" int test(uint64_t step) {
    for(unsigned mode=0;mode<32;mode++) {
        bool tiny=(mode&7)==7 || (COMPACT && (mode&27)==25);
        unsigned expected = tiny ? 8 : ((mode&1) ? 16 : 32);
        if(choose(mode)!=(expected<<20)) return 5;
    }
    Block a={{step},{{0,step},1}};
    Block b={{2*step},{{1,2*step-1},1}};
    Block c={{3*step},{{0,step},2}};
    List pool{{&a,&b,&c},3};
    ori_pool::add(6*step);ori_pool::bind(3*step);
    ori_pool::trim(pool,&a);
    ori_pool::trim(pool,&b);
    ori_pool::trim(pool,&c);
    if(pool.n!=3||!a.oriIdleBytes()||b.oriIdleBytes()||c.oriIdleBytes())return 1;
    b.m_freeList.first={0,2*step};
    ori_pool::unbind(step);
    ori_pool::trim(pool,&b);
    if(pool.n!=2 || pool.p[0]!=&a || pool.p[1]!=&c)return 2;
    c.m_freeList.first={0,3*step};c.m_freeList.n=1;
    ori_pool::unbind(2*step);
    ori_pool::trim(pool,&c);
    ori_pool::trim(pool,&a);
    if(pool.n!=1 || pool.p[0]!=&a)return 3;
    uint64_t out[4];oriGpuBytes(out);
    if(out[0]!=step||out[1]||out[2]!=6*step||out[3]!=5*step)return 4;
    return 0;
}
""".replace("QUERY",query).replace("POLICY",policy).replace("COMPACT","true" if compact else "false")
with tempfile.TemporaryDirectory() as temp:
    exe=Path(temp)/"test"
    subprocess.run([BIN/"clang++.exe","--target=aarch64-linux-android28","-std=c++17","-O2","-ffreestanding","-fno-stack-protector","-static","-nostdlib","-mno-outline-atomics","-I",ROOT/"android/dx","-Wl,-e,test","-Wl,--image-base=0x4000000","-x","c++","-","-o",exe],input=fixture,text=True,check=True)
    elf=lief.parse(str(exe))
    for size in (4096,8<<20,16<<20,32<<20,1<<31):
        cpu=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
        cpu.mem_map(0x4000000,0x100000)
        for seg in elf.segments:
            if seg.type==lief.ELF.Segment.TYPE.LOAD:
                cpu.mem_write(seg.virtual_address,bytes(seg.content))
        stop=0x40ff000
        cpu.reg_write(UC_ARM64_REG_SP,stop-4096)
        cpu.reg_write(UC_ARM64_REG_LR,stop)
        cpu.reg_write(UC_ARM64_REG_X0,size)
        cpu.emu_start(elf.entrypoint,stop,count=100000)
        assert cpu.reg_read(UC_ARM64_REG_PC)==stop
        assert cpu.reg_read(UC_ARM64_REG_X0)==0
        print("ARM64: unit",size,"bytes, spare",size,"bytes, returned",5*size,"bytes, partial blocks retained")
