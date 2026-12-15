"""Verify ARM64 exception dispatch and the first memory access on catch resumption."""
import mmap, re, struct
from build import OUT, ROOT

frames=re.findall(r"^EH_FRAME\(F_([0-9a-f]+)\)$",(ROOT/"android/eh_probe.h").read_text(),re.M)
assert {"1629bf610","163b6b440","1650ee1b0","16357b4d0","16383bf40","1634bb4c0","162a412e0","1628a0680","16289fd80","1651381c0","1624c5fe0","1632ae9e0","16316b210"}<=set(frames) and len(frames)==len(set(frames))
with (OUT/"managed/apk/libunityboot.so").open("rb") as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as image:
    def unpack(fmt,at):return struct.unpack_from("<"+fmt,image,at)
    assert image[:6]==b"\x7fELF\x02\x01" and unpack("H",18)==(183,)
    for tag in (b"SkipTrace frame=%u catch=", b"Read frame=%u slot=%u bytes="):
        assert image.find(tag)>=0,tag
    start,=unpack("Q",40)
    stride,count,strings=unpack("HHH",58)
    sections=[unpack("IIQQQQIIQQ",start+i*stride) for i in range(count)]
    def text(table,offset):
        pos=table[4]+offset
        end=image.find(b"\0",pos,table[4]+table[5])
        assert end>=pos
        return image[pos:end]
    byname={text(sections[strings],row[0]):row for row in sections}
    def entries(section,fmt):
        return struct.iter_unpack(fmt,image[section[4]:section[4]+section[5]])
    dyn=byname[b".dynsym"]
    names=sections[dyn[6]]
    symbols={}
    for name,_,_,_,address,_ in entries(dyn,"<IBBHQQ"):
        key=text(names,name)
        if key.startswith((b"__wrap_F_",b"F_16",b"gmod_gameassembly")):
            symbols[key.decode()]=address
    rel={offset:value for offset,kind,value in entries(byname[b".rela.dyn"],"<QQq") if kind==1027}
    data=byname[b".data.rel.ro"]
    def read_at(addr,fmt):
        assert data[3]<=addr and addr+struct.calcsize("<"+fmt)<=data[3]+data[5]
        return unpack(fmt,addr-data[3]+data[4])[0]
    module=symbols["gmod_gameassembly"]
    base=rel[module+8]
    count=read_at(module+16,"I")
    assert 0<count<1_000_000
    def entry(address):
        lo,hi=0,count
        while lo<hi:
            mid=(lo+hi)//2
            if read_at(base+mid*16,"Q")<address:lo=mid+1
            else:hi=mid
        assert lo<count and read_at(base+lo*16,"Q")==address
        return rel[base+lo*16+8]
    for frame in frames:
        assert entry(int(frame,16))==symbols["__wrap_F_"+frame]!=symbols["F_"+frame],frame
    from mobile_continuations import ENTRIES
    # Stop at the first guest access, before any guest data or target is needed.
    # The broken path used to store the index to a stale frame location first.
    from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM,UC_HOOK_MEM_INVALID,UcError,UC_MEM_READ_UNMAPPED
    from unicorn.arm64_const import UC_ARM64_REG_SP,UC_ARM64_REG_X0
    text_section=byname[b".text"]
    # Execute the exact APK entry. Offline one-shot events must return a
    # zero playing ID, pop one return address and preserve all other fields.
    from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_PC
    audio=entry(0x164712800)
    assert audio==symbols["__wrap_F_164712800"]!=symbols["F_164712800"]
    offset=text_section[4]+audio-text_section[3]
    offline=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
    offline.mem_map(0x10000,0x10000)
    offline.mem_write(0x10000,image[offset:offset+256])
    state=bytearray(b"\xa5"*544)
    struct.pack_into("<Q",state,32,0x17000)
    offline.mem_write(0x12000,bytes(state))
    offline.reg_write(UC_ARM64_REG_X0,0x12000)
    offline.reg_write(UC_ARM64_REG_SP,0x1fff0)
    offline.reg_write(UC_ARM64_REG_LR,0x11000)
    offline.emu_start(0x10000,0x11000,count=32)
    assert offline.reg_read(UC_ARM64_REG_PC)==0x11000
    struct.pack_into("<Q",state,0,0)
    struct.pack_into("<Q",state,32,0x17008)
    assert offline.mem_read(0x12000,len(state))==state
    print("Offline Wwise one-shot entry returns no playing ID and consumes exactly one return address")
    # The scene 70 and ground collision entries are straight-line translations. Check their
    # actual first access as well, without applying a loop-entry correction.
    for target in (*ENTRIES, "1624c6194", "1632aeac1", "16316b474"):
        address=entry(int(target,16))
        if target in ENTRIES:
            assert address==symbols["__wrap_F_"+target]!=symbols["F_"+target]
        else:
            assert address==symbols["F_"+target]
        offset=text_section[4]+address-text_section[3]
        emulator=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
        emulator.mem_map(0x10000,0x10000)
        emulator.mem_write(0x10000,image[offset:offset+4096])
        emulator.reg_write(UC_ARM64_REG_X0,0x12000)
        emulator.reg_write(UC_ARM64_REG_SP,0x1fff0)
        accesses=[]
        def trap(emu,kind,addr,size,val,data):
            accesses.append((kind,addr,size))
            return False
        emulator.hook_add(UC_HOOK_MEM_INVALID,trap)
        try: emulator.emu_start(0x10000,0x11000,count=120)
        except UcError:
            if not accesses:raise
        if target=="1628a0117":
            assert accesses in ([(UC_MEM_READ_UNMAPPED,0x90,8)],[(UC_MEM_READ_UNMAPPED,0xa8,4)]),accesses
        else:
            assert accesses==[(UC_MEM_READ_UNMAPPED,0x1667640f8,8)],accesses
        print(target,"ARM64 catch continuation starts at the expected recovery block")
    from mobile_audio_check import check_reset_guard
    plt={}
    for index,(_,info,_) in enumerate(entries(byname[b".rela.plt"],"<QQq")):
        name,=unpack("I",dyn[4]+(info>>32)*dyn[9])
        plt[text(names,name)]=byname[b".plt"][3]+32+index*16
    check_reset_guard(image, text_section, entry, plt[b"memcpy"])
    # The handler remains the original translation and receives the original exception.
    for handler in (0x1651ceb30,0x1651cea77,0x1652560c2,0x1628a077b,0x165138553,0x1651d0400,0x1651ef860,0x165255ca0,0x1650ee26a,0x1651ded60,0x1651dedb6,0x16357b84c,0x16357b8b0,0x1651e60b0,0x1651e6102,0x16383c0b2,0x16383c189,0x1651ddd60,0x1651d0950,
                    0x1651c6570,0x1651db0e0,0x1651d9a50,0x1622f6530):
        assert entry(handler)==symbols[f"F_{handler:x}"]
    print("Verified",len(frames),"ARM64 exception wrappers in the relocated function table and original handlers for scenes 2, 5, 8 and 70 including the offline continuation")
