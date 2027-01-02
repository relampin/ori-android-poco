"""Verify actual linked task-0 and task-11 routing in the ARM64 library, without a device."""
import argparse
import json
import mmap
import struct
from contextlib import contextmanager

from unicorn import (Uc,UC_ARCH_ARM64,UC_MODE_ARM,UC_HOOK_MEM_READ,
                     UC_HOOK_MEM_FETCH_UNMAPPED,UC_HOOK_MEM_WRITE)
from unicorn.arm64_const import UC_ARM64_REG_PC,UC_ARM64_REG_X0,UC_ARM64_REG_LR
from mobile_wide import WORK,EXPECTED,digest,roles
from boot import GAME,MODULES


# Follow the same chained Win64 unwind records as runtime/cxxeh.c.
# Parse only the two pinned local images. Never ship copies of their tables.
def recovery(image):
    filename,expected,base,_=MODULES[image]
    path=GAME/filename
    if digest(path)!=expected:raise ValueError("Image mismatch "+filename)
    raw=path.read_bytes()
    def u32(d,k):return struct.unpack_from("<I",d,k)[0]
    pe=u32(raw,60)
    count,=struct.unpack_from("<H",raw,pe+6)
    header,=struct.unpack_from("<H",raw,pe+20)
    opt=pe+24
    assert raw[pe:pe+4]==b'PE\0\0' and raw[opt:opt+2]==b'\x0b\x02'
    pdata,sz=struct.unpack_from("<II",raw,opt+112+8*3)
    buf=bytearray(u32(raw,opt+56))
    for i in range(count):
        va,n,start=struct.unpack_from("<III",raw,opt+header+i*40+12)
        buf[va:va+n]=raw[start:start+n]
    def word(k):return u32(buf,k)
    special=set()
    owners=set()
    info_seen=set()
    for off in range(pdata,pdata+sz,12):
        start,end,ui=struct.unpack_from("<III",buf,off)
        for _ in range(32):
            p=ui+4+((buf[ui+2]+1)&~1)*2
            if not (buf[ui]&32):break
            ui=word(p+8)
        else:raise ValueError("Unwind cycle")
        if not (buf[ui]&24):continue
        owners.add(base+start)
        fi=word(p+4)
        if fi in info_seen or fi+28>len(buf) or not 0x19930520<=word(fi)<=0x19930522:continue
        info_seen.add(fi)
        for i in range(word(fi+4)):
            act=word(word(fi+8)+8*i+4)
            if act:special.add(base+act)
        for i in range(word(fi+12)):
            t=word(fi+16)+20*i
            for j in range(word(t+12)):
                special.add(base+word(word(t+16)+20*j+12))
    return {"F_"+format(k,"x") for k in special},{"F_"+format(k,"x") for k in owners}


@contextmanager
def library(variant=""):
    lib=WORK.parent.parent/("apk"+variant)/"libunityboot.so"
    with lib.open("rb") as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as data:
        assert data[:6]==b"\x7fELF\x02\x01" and data[18:20]==b"\xb7\x00"
        off=struct.unpack_from("<Q",data,40)[0]
        size,num,idx=struct.unpack_from("<HHH",data,58)
        sections=[struct.unpack_from("<II4QIIQQ",data,off+i*size) for i in range(num)]
        def name(base,i):
            start=base+i
            return data[start:data.find(b"\0",start)]
        sec={name(sections[idx][4],r[0]):r for r in sections}
        symbols={}
        dyn=sec[b".dynsym"]
        strings=sec[b".dynstr"][4]
        for i in range(dyn[4],dyn[4]+dyn[5],dyn[9]):
            k,_,_,_,addr,n=struct.unpack_from("<IBBHQQ",data,i)
            if data[strings+k:strings+k+2] in (b"F_",b"or",b"__"):
                key=name(strings,k)
                if key.startswith((b"F_",b"ori_wide_F_",b"ori_control_F_",b"__wrap_F_",b"ori_pair_")) or key==b"ori_logic_mask":
                    symbols[key.decode()]=(addr,n)
        yield data,sec,symbols


def check(variant=""):
    if variant not in ("", "-pgo-train", "-pgo-use"):
        raise ValueError("Unknown wide build")
    audit=json.loads((WORK.with_name(WORK.name+variant)/"audit.json").read_text())
    assert audit["fingerprint"]==EXPECTED
    chosen={name:row for name,row in audit["table"].items() if audit["stats"][name][0]}
    masks=roles()
    assert len(chosen)==594
    for image in ("gameassembly","unityplayer"):
        special,owners=recovery(image)
        assert (special|owners).isdisjoint(chosen),image
        print(image,len(special),"recovery entries and",len(owners),"handler owners outside trial")
    with library(variant) as (data,sec,sym):
        assert {n.removeprefix("ori_wide_") for n in sym if n.startswith("ori_wide_F_")}==set(chosen)
        paired=variant=="-pgo-use"
        controls={n.removeprefix("ori_control_") for n in sym if n.startswith("ori_control_F_")}
        assert controls==(set(chosen) if paired else set())
        if paired:
            baseline=json.loads((WORK/"audit.json").read_text())
            assert baseline["table"]==audit["table"] and baseline["fingerprint"]==EXPECTED
        text=sec[b".text"]
        u=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
        def page(uc,kind,addr,size,val,ctx):
            assert text[3]<=addr<text[3]+text[5],hex(addr)
            base=addr&~4095
            offset=base+text[4]-text[3]
            uc.mem_map(base,4096)
            uc.mem_write(base,data[offset:offset+4096])
            return True
        u.hook_add(UC_HOOK_MEM_FETCH_UNMAPPED,page)
        # The two hidden flags are in BSS near the visible trial state.
        bss=sym["ori_logic_mask"][0]&~4095
        u.mem_map(bss-4096,12288)
        reads,writes=[],[]
        u.hook_add(UC_HOOK_MEM_READ,lambda uc,k,a,s,v,c:reads.append((a,s)))
        u.hook_add(UC_HOOK_MEM_WRITE,lambda uc,k,a,s,v,c:writes.append((a,s,v)))
        first=sym["__wrap_"+next(iter(chosen))][0]
        u.emu_start(first,0,count=2)
        assert len(reads)==1 and reads[0][1] in (1,4)
        selector=reads[0]
        # Clang can use a byte load to check bits 11 and 12.
        active=selector[0]&~3
        assert selector in ((active,4),(active+1,1))
        seen=None
        gated=set()
        original=set()
        loads=0
        for name,row in chosen.items():
            mask_bits=masks[tuple(row)]
            gate=sym["__wrap_"+name][0]
            base=sym[name][0]
            alt,n=sym["ori_wide_"+name]
            assert len({base,gate,alt})==3,name
            gated.add(gate)
            original.add(base)
            offset=alt+text[4]-text[3]
            count=sum((op&0x3ffffc00)==0x38bfc000 for op, in
                      struct.iter_unpack("<I",data[offset:offset+n]))
            assert count==audit["stats"][name][0]>0,name
            loads+=count
            if paired:
                ctrl,length=sym["ori_control_"+name]
                assert ctrl not in (base,gate,alt)
                address=ctrl+text[4]-text[3]
                ctrl_loads=sum((op&0x3ffffc00)==0x38bfc000 for op, in
                               struct.iter_unpack("<I",data[address:address+length]))
                assert ctrl_loads==baseline["stats"][name][0]>0,name
            for i,mask in enumerate((0,16,64,1088,3136,2048,4112,4096)*(2 if paired else 1)):
                fast=bool(mask&mask_bits)
                bit=4 if mask&4096 else 1 if row[0]=='unity' else 2
                target=(ctrl if i>=8 else alt) if fast else base
                u.mem_write(active,struct.pack("<I",mask))
                prior=(7-bit if mask in (2048,4096) else 0) | (8 if i>=8 else 0)
                if seen is not None:u.mem_write(seen,struct.pack("<I",prior))
                reads.clear()
                writes.clear()
                u.reg_write(UC_ARM64_REG_X0,0x123456789)
                u.reg_write(UC_ARM64_REG_LR,0x234567890)
                u.emu_start(gate,target,count=24)
                assert u.reg_read(UC_ARM64_REG_PC)==target,(name,mask)
                assert u.reg_read(UC_ARM64_REG_X0)==0x123456789
                assert u.reg_read(UC_ARM64_REG_LR)==0x234567890
                assert reads and reads[0] in ((active,4),(active+1,1)),(name,mask,reads)
                if fast:
                    if seen is None:seen=writes[0][0]
                    assert seen!=active and writes==[(seen,4,bit|prior)]
                    assert reads[1:]==[(seen,4)]
                else:assert len(reads)==1 and not writes,(name,mask,reads,writes)
        # The real translation tables must point to the wrappers for
        # indirect calls. This also catches a linker that ignored --wrap.
        rela=sec[b".rela.dyn"]
        refs=set()
        targets=gated|original
        for i in range(rela[4],rela[4]+rela[5],rela[9]):
            _,ty,entry=struct.unpack_from("<QQq",data,i)
            if ty==1027 and entry in targets:refs.add(entry)
        assert refs==gated,(len(refs&gated),len(refs&original))
        print(len(chosen),"linked gates,",len(chosen)*(16 if paired else 8),"ARM64 paths,",loads,
              "RCpc loads,",len(refs),"distinct wrapped table targets verified")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=["pgo-train","pgo-use"])
    name=parser.parse_args().variant
    check("-"+name if name else "")
