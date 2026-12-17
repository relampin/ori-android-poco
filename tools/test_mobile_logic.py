"""Offline checks of real ARM64 objects. Counts include dispatch, not CPU timings."""
import hashlib
from pathlib import Path
from random import Random
import struct
import sys
import subprocess
from tempfile import TemporaryDirectory

import lief
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from unicorn.arm64_const import (UC_ARM64_REG_LR, UC_ARM64_REG_SP, UC_ARM64_REG_PC,
                                UC_ARM64_REG_X0, UC_CPU_ARM64_MAX)
from boot import BIN, FLAGS, SRC
from mobile_logic import COPY, GATHER
from mobile_unity import mobile
from test_rcpc_gather import callsites, CALLER
from mobile_rcpc import instructions

# Loop entry after the optional jobs path, exit before the next guest read.
# The offsets and live registers are specific to these exact instruction streams.
SLICES = [
    ("jobs330.o", "chunk_0426.o", 0x13c8, 0x1420, "24d4d8f26e92ac80e86484e6f13f7f29a980fa0af894862dea7c88e4e849e41b"),
    ("logic330.o", "logic426.o", 0x1338, 0x1640, "a86a044a05438ef5ab53dd3bba72db46114231d28074628d69ed5e462472668a")
]
STUB = r"""
#include "managed/logic_trial.h"
unsigned ori_logic_mask,ori_logic_active,ori_logic_fast,ori_copy_mode;
LogicCounts ori_logic_counts;
"""
STATE, BUF, STACK, STOP = 0x1000000, 0x1010000, 0x1020000, 0x1030000
rng = Random(243)
DATA, REGS, SAVED = (rng.randbytes(4096) for _ in range(3))


def packaged(cpu,base):
    """Run the clean paths from the library verified by test_managed --check."""
    lib=mobile.parent/"apk/libunityboot.so"
    names={base,GATHER,"ori_logic_mask","ori_logic_fast","ori_logic_counts"}
    output=subprocess.check_output([BIN/"llvm-nm.exe","--dynamic",lib],text=True)
    sym={line.split()[-1]:int(line.split()[0],16) for line in output.splitlines()
         if line.split() and line.split()[-1] in names}
    assert set(sym)==names
    with lib.open("rb") as file:
        header=file.read(64)
        assert header[:6]==b"\x7fELF\x02\x01" and header[18:20]==b"\xb7\x00"
        file.seek(struct.unpack_from("<Q",header,32)[0])
        size,num=struct.unpack_from("<HH",header,54)
        text,=[ph for ph in (struct.unpack("<II6Q",file.read(size)) for _ in range(num))
               if ph[0]==1 and ph[1]&1]
        for name in (base,GATHER):
            address=sym[name]&~4095
            offset=address-text[3]
            assert 0<=offset<=text[5]-0x4000
            file.seek(text[2]+offset)
            cpu.mem_map(address,0x4000)
            cpu.mem_write(address,file.read(0x4000))
    # Discover the hidden selector via the first two load instructions.
    # Leave the rest of the app unmapped, including the metering GOT.
    page=sym["ori_logic_mask"]&~4095
    cpu.mem_map(page,4096)
    loads=[]
    hook=cpu.hook_add(UC_HOOK_MEM_READ,lambda uc,kind,addr,size,value,ctx:loads.append((addr,size)))
    for entry in (sym[GATHER],sym[base]+SLICES[1][2]+4):
        cpu.emu_start(entry,entry+8,count=2)
    cpu.hook_del(hook)
    assert len(loads)==2 and loads[0]==loads[1] and loads[0][1]==4
    active=loads[0][0]
    assert page<=active<page+4096 and active not in sym.values()
    return sym[base],sym[GATHER],active,sym["ori_logic_fast"],sym["ori_logic_counts"]


def machine(folder, version):
    a,b,begin,end,digest = SLICES[bool(version)]
    sec = lief.parse(str(mobile/a))
    assert hashlib.sha256(bytes(sec.get_section(".text."+COPY).content)).hexdigest()==digest
    assert callsites(mobile/b)==[0xecc,0xf94,0x1a0c,0x1af0]
    if version:
        orig = mobile/"chunk_0426.o"
        assert instructions(orig,CALLER)==instructions(mobile/b,CALLER)
        assert instructions(orig,GATHER)==instructions(mobile/b,"ori_logic_original")
    cpu=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
    cpu.ctl_set_cpu_model(UC_CPU_ARM64_MAX)
    cpu.mem_map(STATE,0x40000)
    if version>=2:
        routine,gather,active,fast,stats=packaged(cpu,"ori_main_rcpc" if version==3 else "ori_main_base")
    else:
        elf=load_objects(cpu,folder,version,a,b)
        routine=elf.get_symbol(COPY).value
        gather=elf.get_symbol(GATHER).value
        if version:
            active=elf.get_symbol("ori_logic_active").value
            stats=elf.get_symbol("ori_logic_counts").value
            fast=elf.get_symbol("ori_logic_fast").value
    return runner(cpu,version,routine,gather,begin,end,active if version else 0,
                  fast if version else 0,stats if version else 0)


def load_objects(cpu,folder,version,a,b):
    path=folder/f"isolated{version}"
    # Only enter the two verified ranges. Other dependencies of the outer
    # function are unreachable, and a jump to address zero faults the test.
    subprocess.run([BIN/"ld.lld.exe","-static","--gc-sections","--entry="+GATHER,
                    "--undefined="+COPY,"--image-base=0x4000000","--no-relax",
                    "--unresolved-symbols=ignore-all",mobile/a,mobile/b,folder/"stub.o","-o",path],check=True)
    elf=lief.parse(str(path))
    cpu.mem_map(0x4000000,0x1000000)
    for seg in elf.segments:
        if seg.type==lief.ELF.Segment.TYPE.LOAD:
            cpu.mem_write(seg.virtual_address,bytes(seg.content))
    return elf


def runner(cpu,version,routine,gather,begin,end,active,fast,stats):
    def run(unit,mode,n,src,dst,index,trace):
        if version:
            bit=1 if unit==330 else 2
            mask=(3-bit)*5 if mode<0 else bit*mode
            cpu.mem_write(active,struct.pack("<I",mask))
            cpu.mem_write(fast,struct.pack("<I",mode & 1))
            cpu.mem_write(stats,bytes(32))
        cpu.mem_write(BUF,DATA)
        cpu.reg_write(UC_ARM64_REG_SP,STOP+4096)
        if unit==426:
            pc,stop=gather,STOP
            cpu.mem_write(BUF,struct.pack("<Q",BUF+dst))
            cpu.mem_write(STATE,REGS)
            cpu.mem_write(STACK,SAVED)
            for idx,value in ((1,BUF),(2,index),(4,STACK+2048),(8,n),(9,BUF+src)):
                cpu.mem_write(STATE+8*idx,struct.pack("<Q",value & ((1<<64)-1)))
            cpu.reg_write(UC_ARM64_REG_X0,STATE)
            cpu.reg_write(UC_ARM64_REG_LR,stop)
        else:
            pc,stop=routine+begin,routine+end
            for reg,val in ((2,n),(21,BUF+src),(22,BUF+dst)):
                cpu.reg_write(UC_ARM64_REG_X0+reg,val)
        count=0
        accesses=[]
        if trace:
            cpu.ctl_flush_tb()
            def code(uc,address,size,_):
                nonlocal count
                count+=1
                ins=int.from_bytes(uc.mem_read(address,size),"little")
                # Include DMB and acquire/release operations, ignoring registers.
                if ins & 0xfffff0ff == 0xd50330bf:accesses.append(("dmb",ins))
                # The static check in mobile_main validates the exact replacements.
                # Normalize LDAPR here only for comparing load widths and order.
                if version==3 and ins & 0x3ffffc00 == 0x38bfc000:
                    ins=(ins & 0xc00003ff) | 0x08dffc00
                if ins & 0x3fbffc00 == 0x089ffc00:accesses.append(("ordered",ins>>10))
            def memory(uc,kind,addr,size,value,_):
                accesses.append((kind,addr,size))
            h=cpu.hook_add(UC_HOOK_CODE,code)
            m=cpu.hook_add(UC_HOOK_MEM_READ|UC_HOOK_MEM_WRITE,memory,begin=BUF,end=BUF+4095)
        cpu.emu_start(pc,stop,count=20000)
        assert cpu.reg_read(UC_ARM64_REG_PC)==stop
        if trace:
            cpu.hook_del(h)
            cpu.hook_del(m)
            cpu.ctl_flush_tb()
            assert count and (n<=0 or accesses),(unit,n,mode,count)
        if version:
            expect=(1,n,int(n<4),mode & 1) if n>0 and mode>=4 else (0,0,0,0)
            assert struct.unpack("<4Q",cpu.mem_read(stats,32))==expect,(unit,n,mode)
        rest=([cpu.mem_read(a,4096) for a in (STATE,STACK)] if unit==426 else
              [cpu.reg_read(UC_ARM64_REG_X0+r) for r in (8,9,10,21,22)])
        return (cpu.mem_read(BUF,4096),rest,accesses),count
    return run


def cases(unit):
    if unit==330:
        for n in (1,2,3,4,7,9,16,31,64):
            for src in range(1024,1032):
                for dst in [*range(2048,2056),*(src+k for k in (0,1,-1,8,-8,15,-15,16))]:
                    yield n,src,dst,0
    else:
        for n in (-2147483648,-2,0,1,2,3,4,5,7,8,9,16,31,64,127):
            for index in (-3,0,1,3):
                for src in range(1024,1028):
                    for dst in [*range(2048,2052),*(src+4*index+k for k in (0,1,-1,16))]:
                        yield n,src,dst,index


def compare(folder):
    # Recreate the control from verified inputs on a fresh mobile build.
    if not (mobile/"jobs330.o").is_file():
        import mobile_jobs
        mobile_jobs.build()
    subprocess.run([*FLAGS,"-I",SRC,"-c","-x","c","-","-o",folder/"stub.o"],input=STUB,text=True,check=True)
    prev,new=(machine(folder,i) for i in range(2))
    linked=machine(folder,2) if "--linked" in sys.argv else None
    rcpc=machine(folder,3) if linked else None
    print("ARM64 instruction counts: 0.20.42 / other unit / reference / candidate / metered reference / metered candidate")
    for unit in (330,426):
        checks=traces=0
        width=16 if unit==330 else 4
        for n,src,dst,index in cases(unit):
            trace=not index and src<1026 and (2048<=dst<=2049 or dst==src+1)
            args=(n,src,dst,index,trace)
            baseline,old=prev(unit,0,*args)
            expected=bytearray(DATA)
            for i in range(n):
                start=src+4*index+16*i
                expected[dst+width*i:dst+width*(i+1)]=expected[start:start+width]
            if unit==426:struct.pack_into("<Q",expected,0,BUF+dst+4*max(0,n))
            assert baseline[0]==expected,(unit,args)
            totals=[old]
            for mode in (-1,0,1,4,5):
                actual,count=new(unit,mode,*args)
                assert actual==baseline,(unit,mode,args,[a==b for a,b in zip(actual,baseline)])
                if linked and mode<4:
                    assert linked(unit,mode,*args)==(actual,count),(unit,mode,args)
                    if unit==330:
                        assert rcpc(unit,mode,*args)==(actual,count),("rcpc",unit,mode,args)
                totals.append(count)
            if trace:
                traces+=1
                if src-1024==dst-2048:
                    print(unit,n,"misaligned" if src%4 else "aligned",*totals)
            checks+=1
        print(unit,checks,"cases x 5 paths,",traces,"with access and barrier traces passed")
    if linked:print("Packaged 330 loops (base and RCpc) and 426 matched the objects in all 3 clean modes")


if __name__=="__main__":
    with TemporaryDirectory() as folder:
        compare(Path(folder))
