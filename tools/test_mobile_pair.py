"""Run all three 426 callers on synthetic ARM64 state and private arrays."""
from pathlib import Path
from random import Random
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import lief
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_SP, UC_ARM64_REG_PC, UC_ARM64_REG_X0, UC_CPU_ARM64_MAX
from boot import FLAGS, SRC
from mobile_pair import NATIVE, CALLER, BASE, FAST, LEAF, GATHER, mobile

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
    if "--linked" in sys.argv:
        from test_mobile_wide import library
        with library() as (image,sections,symbols):
            text=sections[b".text"]
            for name in (NATIVE,LEAF):
                start,n=symbols[name]
                pos=start+text[4]-text[3]
                assert n==elf.get_symbol(name).size>0
                assert image[pos:pos+n]==bytes(elf.get_content_from_virtual_address(addr(name),n))
                print(name,n,"bytes match the linked Android library")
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
    for name in (GATHER,LEAF,BASE,FAST,NATIVE):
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
        native=fast and bool(mask&8192)
        assert seen==([NATIVE] if native else [FAST if fast else BASE]+[LEAF if fast else GATHER]*calls),seen
        assert struct.unpack("<3Q",u.mem_read(addr("ori_pair_counts"),24))==(
            int(bool(mask&128)),int(mask&192==192),int(fast)+int(native))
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
                for simple,second in ((True,False),(False,False),(False,True)):
                    put(state+64,int(simple))
                    if not simple:
                        data[buf+0x4000-state:buf+0x4200-state]=bytes(512)
                        put(buf+0x4008,int(second))
                        put(stack+0x30,0)
                        put(stack+0x48,buf+0x1000)
                        put(stack+0x98,buf+0x7000)
                        put(stack+0xa0,buf+0x7100)
                    calls=32 if simple or second else 16
                    ref=run(BASE,0)
                    for mask in (0,16,32,64,128,192,8192,8256,8384):
                        assert run(CALLER,mask)==ref,(index,offset,zero,mask,simple,second)
                        count+=1
    print(count,"ARM64 comparisons matched, all four gather sites")
    # Put the output on top of subsequent source values and use an
    # unaligned cursor. The next load must see the preceding write.
    aliases=0
    for delta in (-1,0,1,16,32):
        for misalign in range(8):
            cursor=buf+misalign
            put(stack+0x70,cursor)
            put(cursor,buf+0x2000+offset+delta)
            assert run(CALLER,64)==run(CALLER,64|8192),(delta,misalign)
            aliases+=1
    print(aliases,"overlapping output and unaligned cursor comparisons passed")
