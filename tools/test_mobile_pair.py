"""Run both branches of the 426 caller on synthetic ARM64 state and private arrays."""
from pathlib import Path
from random import Random
import struct
import subprocess
from tempfile import TemporaryDirectory
import lief
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_SP, UC_ARM64_REG_PC, UC_ARM64_REG_X0, UC_CPU_ARM64_MAX
from boot import FLAGS, SRC
from mobile_pair import CALLER, BASE, FAST, LEAF, GATHER, mobile

STUB="""
#include "managed/logic_trial.h"
unsigned ori_logic_mask,ori_logic_active,ori_logic_fast;
LogicCounts ori_logic_counts;
PairCounts ori_pair_counts;
"""
state,buf,stack,stop=0x1000000,0x1010000,0x1030000,0x1050000
with TemporaryDirectory() as tmp:
    exe=Path(tmp)/"pair"
    subprocess.run([*FLAGS,"-I",SRC,"-static","-nostdlib","-Wl,--gc-sections","-Wl,-e,"+CALLER,
                    "-Wl,--image-base=0x4000000",mobile/"pair426.o","-x","c","-","-o",exe],
                   input=STUB,text=True,check=True)
    elf=lief.parse(str(exe))
    def addr(name):return elf.get_symbol(name).value
    u=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
    u.ctl_set_cpu_model(UC_CPU_ARM64_MAX)
    u.mem_map(0x4000000,0x200000)
    for seg in elf.segments:
        if seg.type==lief.ELF.Segment.TYPE.LOAD:u.mem_write(seg.virtual_address,bytes(seg.content))
    u.mem_map(state,0x60000)
    u.mem_map(0x161220000,0x20000)
    rng=Random(246)
    u.mem_write(0x161220000,rng.randbytes(0x20000))
    seen=[]
    for name in (GATHER,LEAF,BASE,FAST):
        def mark(uc,pc,size,context):seen.append(context)
        u.hook_add(UC_HOOK_CODE,mark,name,addr(name),addr(name))

    def run(name,mask):
        u.mem_write(state,bytes(data))
        u.mem_write(addr("ori_pair_counts"),bytes(24))
        u.mem_write(addr("ori_logic_active"),struct.pack("<I",mask))
        for reg,x in ((UC_ARM64_REG_X0,state),(UC_ARM64_REG_LR,stop),(UC_ARM64_REG_SP,stop+8192)):
            u.reg_write(reg,x)
        seen.clear()
        u.emu_start(addr(name),stop,count=100000)
        assert u.reg_read(UC_ARM64_REG_PC)==stop
        fast=bool(mask&64)
        assert seen==[FAST if fast else BASE]+[LEAF if fast else GATHER]*32,seen
        assert struct.unpack("<3Q",u.mem_read(addr("ori_pair_counts"),24))==(
            int(bool(mask&128)),int(mask==192),int(fast))
        return u.mem_read(state,len(data))

    def put(p,x):struct.pack_into("<Q",data,p-state,x)
    count=0
    for index in (0,1,2):
        for offset in (0,1,2,3,4,7,8,15):
            for zero in (True,False):
                data=bytearray(rng.randbytes(0x32000))
                put(state+8,0 if zero else buf+0x8000)
                put(state+16,index)
                put(state+32,stack)
                put(state+64,1)
                put(state+72,buf+0x4000)
                for i in (0x58,0x60,0x68):put(stack+i,buf+0x1000+i*8+offset)
                put(stack+0x70,buf)
                put(stack+0x78,buf+0x2000+offset)
                put(stack+0x80,buf+0x3000)
                put(stack+0x88,buf+0x9000)
                put(stack+0xa8,buf+0x5000)
                put(buf,buf+0x6000+offset)
                for i in range(8):put(buf+0x8000+8*i,i)
                data[buf+0x5000-state:buf+0x5100-state]=bytes(256)
                ref=run(BASE,0)
                for mask in (0,16,32,64,128,192):
                    assert run(CALLER,mask)==ref,(index,offset,zero,mask)
                    count+=1
    print(count,"ARM64 comparisons matched; 32 gathers per caller")
