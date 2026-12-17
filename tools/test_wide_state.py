"""Differential smoke test of linked guest state to first call or return.

These synthetic inputs exercise entry paths. Unknown guest pointers, a
bounded instruction budget and inlined calls can prevent a comparison.
Never treat a skipped or partial path as an end-to-end run.
"""
from collections import Counter
import json
import struct

import unicorn as uc
from unicorn.arm64_const import (UC_ARM64_REG_X0,UC_ARM64_REG_X1,UC_ARM64_REG_X2,
                                UC_ARM64_REG_LR,UC_ARM64_REG_PC,
                                UC_ARM64_REG_SP,UC_CPU_ARM64_MAX)
from test_mobile_wide import WORK,library
from mobile_wide import roles

STATE=0x200000000
HEAP=STATE+0x4000
STACK=STATE+0xc000
HOST=STATE+0x10000
STOP=STATE+0x30000


def exercise(data,sec,symbols,table):
    text=sec[b".text"]
    u=uc.Uc(uc.UC_ARCH_ARM64,uc.UC_MODE_ARM)
    u.ctl_set_cpu_model(UC_CPU_ARM64_MAX)
    u.mem_map(STATE,0x30000)
    v,p,size=sec[b".rodata"][3:6]
    page=v&~4095
    u.mem_map(page,(v-page+size+4095)&~4095,uc.UC_PROT_READ)
    u.mem_write(v,data[p:p+size])
    def fetch(cpu,kind,a,n,val,ctx):
        region=text if text[3]<=a<text[3]+text[5] else sec[b".plt"]
        if not region[3]<=a<region[3]+region[5]:return False
        base=a&~4095
        pos=base+region[4]-region[3]
        cpu.mem_map(base,4096,uc.UC_PROT_EXEC|uc.UC_PROT_READ)
        cpu.mem_write(base,data[pos:pos+4096])
        return True
    u.hook_add(uc.UC_HOOK_MEM_FETCH_UNMAPPED,fetch)
    # O0 GameAssembly objects call libc even for tiny, fixed-size moves.
    # Emulate bounded copies between scratch regions only.
    dyn,rel=sec[b".dynsym"],sec[b".rela.plt"]
    libc={}
    for i in range(rel[5]//rel[9]):
        _,info,_=struct.unpack_from("<QQq",data,rel[4]+i*rel[9])
        name=struct.unpack_from("<I",data,dyn[4]+(info>>32)*dyn[9])[0]+sec[b".dynstr"][4]
        label=data[name:data.find(b"\0",name)]
        if label in (b"memcpy",b"memset"):
            libc[sec[b".plt"][3]+32+i*16]=label
    def block(cpu,a,n,ctx):
        if a in libc:
            dst,src,size=[cpu.reg_read(r) for r in (UC_ARM64_REG_X0,UC_ARM64_REG_X1,UC_ARM64_REG_X2)]
            if size<=4096 and STATE<=dst<=STOP-size:
                if libc[a]==b"memset":b=bytes([src&255])*size
                elif STATE<=src<=STOP-size:b=bytes(cpu.mem_read(src,size))
                else:
                    cpu.emu_stop()
                    return
                if size:cpu.mem_write(dst,b)
                cpu.reg_write(UC_ARM64_REG_PC,cpu.reg_read(UC_ARM64_REG_LR))
                return
        if not lo<=a<hi:
            # Follow only an LLD long-branch veneer (adrp/add/br x16).
            if text[3]<=a<text[3]+text[5]:
                ops=struct.unpack_from("<III",data,a+text[4]-text[3])
                if (ops[0]&0x9f00001f==0x90000010 and ops[1]&0xffc003ff==0x91000210
                        and ops[2]==0xd61f0200):return
            cpu.emu_stop()
    u.hook_add(uc.UC_HOOK_BLOCK,block)
    # Synthetic globals. Compare all touched pages and
    # restore them between runs, including paths that end on unknown data.
    dirty=set()
    def write(cpu,kind,a,n,val,ctx):
        dirty.update(range(a&~4095,a+n,4096))
    pages=set()
    def allocate(cpu,kind,a,n,val,ctx):
        page=a&~4095
        cpu.mem_map(page,4096)
        pages.add(page)
        cpu.mem_write(page,globals_page)
        return True
    u.hook_add(uc.UC_HOOK_MEM_READ_UNMAPPED|uc.UC_HOOK_MEM_WRITE_UNMAPPED,allocate,
               begin=0x160000000,end=0x167ffffff)
    u.hook_add(uc.UC_HOOK_MEM_WRITE,write,begin=0x160000000,end=0x167ffffff)
    saved=u.context_save()
    def run(symbol,mem):
        nonlocal lo,hi
        lo,n=symbols[symbol]
        hi=lo+n
        for addr in dirty:u.mem_write(addr,globals_page)
        dirty.clear()
        u.context_restore(saved)
        u.mem_write(STATE,mem)
        u.mem_write(HOST,bytes(0x20000))
        u.reg_write(UC_ARM64_REG_X0,STATE)
        u.reg_write(UC_ARM64_REG_LR,STOP)
        u.reg_write(UC_ARM64_REG_SP,STOP-32)
        try:u.emu_start(lo,STOP,count=12000)
        except uc.UcError as e:
            if e.errno in (uc.UC_ERR_READ_UNMAPPED,uc.UC_ERR_WRITE_UNMAPPED):
                return None
            raise
        pc=u.reg_read(UC_ARM64_REG_PC)
        if lo<=pc<hi or pc in libc:return None
        return pc,u.mem_read(STATE,0x10000),{p:u.mem_read(p,4096) for p in dirty}
    lo=hi=0
    counts=Counter()
    checked=set()
    mismatches=[]
    completed=set()
    for case in range(10):
        globals_page=struct.pack("<Q",HEAP if case in (1,3) else 0)*512
        for addr in pages:u.mem_write(addr,globals_page)
        for name in table:
            pointer=HEAP+(case==2)
            mem=bytearray(struct.pack("<Q",pointer if case in (1,2,3,6,8) else 0)*8192)
            for i in range(16):
                x=STACK if i==4 else (i&3 if case==3 and i in (2,8,9) else pointer+256*i)
                if i!=4 and case==4:x=HEAP
                if i!=4 and case==5:x=HEAP if i==1 else 0
                # Microsoft x64 calling convention. Also cover short count,
                # null and pointer arguments in RDX, R8 and R9.
                if case>=6 and i in (2,8,9):
                    x={6:(0,0,0),7:(1,4,0),8:(HEAP+128,8,1),9:(2,HEAP+64,16)}[case][(2,8,9).index(i)]
                struct.pack_into("<Q",mem,i*8,x)
            mem[128:1024]=bytes(896)
            struct.pack_into("<Q",mem,384,HEAP)
            base=run(name,bytes(mem))
            alt=run("ori_wide_"+name,bytes(mem))
            if base is None or alt is None:
                counts["unresolved"]+=1
            elif base[0]!=alt[0]:
                counts["different boundary"]+=1
            elif base[1:]!=alt[1:]:
                mismatches.append((name,case,hex(base[0]),next((i for i in range(65536) if base[1][i]!=alt[1][i]),'globals')))
            else:
                counts["return" if base[0]==STOP else "first call"]+=1
                checked.add(name)
                if base[0]==STOP:completed.add(name)
    print("Synthetic entry paths",dict(counts),"across",len(checked),"functions")
    print("Mismatches at identical boundaries",len(mismatches),mismatches[:5])
    print("At least one complete synthetic return for",len(completed),"functions")
    # Refuse a silent drop in coverage on the pinned build.
    masks=roles()
    for name,bit,minimum,returns in (("logic",2048,458,210),("render",4096,57,33)):
        subset={key for key,row in table.items() if masks[tuple(row)]&bit}
        matches=len(checked&subset)
        full=len(completed&subset)
        print(name,len(subset),"comparable",matches,"with complete returns",full)
        assert matches>=minimum and full>=returns
    assert not mismatches


if __name__=="__main__":
    table=json.loads((WORK/"audit.json").read_text())["table"]
    with library() as (data,sec,symbols):
        exercise(data,sec,symbols,table)
