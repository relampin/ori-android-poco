"""ARM64 memory-only check of the supplied atlas mip selections."""
from collections import Counter
import hashlib,json,re,struct,subprocess,tempfile
from pathlib import Path
import lief
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_X0,UC_ARM64_REG_X1,UC_ARM64_REG_X2,UC_ARM64_REG_LR,UC_ARM64_REG_SP,UC_ARM64_REG_PC
from build import BIN,ROOT,OUT
from managed_inputs import GAME,SUPPLIED,OPTIONAL,digest
from mobile_mips import FILES,LEVEL70_FILES,POST_FILES,location,UnityPy,io

code=r"""
#include <stddef.h>
#include "android/managed/scene_mips.h"
int apply(unsigned id,void *base,size_t length){
    return has_mips(id)?select_mips(id,base,length):0;
}
"""
out=OUT/"managed/apk"
report=json.loads((OUT/"managed/mip-selection-0218.json").read_text())
rows=[tuple(map(int,row)) for row in re.findall(r"\{(\d+),(\d+)u,(\d+)u,(\d+)u\}",(out/"mip_selection.inc").read_text())]
assert len(rows)==report["edits"]==2094 and report["atlas_count"]==350 and report["reduced"]==349
ui=[row for row in report["textures"] if row["stage"]=="302/303"]
assert len(ui)==78 and sum(row["rgba8_bytes"] for row in ui if row["file"]=="sharedassets1.assets")==49_152_296
assert len([t for t in ui if t["file"]=="sharedassets24.assets" and t["mobile"]==[512,512]])==4
assert sum(row["stage"]=="4/5" for row in report["textures"])==23
assert sum(row["stage"]=="4/5" and row["file"]=="sharedassets3.assets" for row in report["textures"])==7
assert sum(row["stage"]=="3" for row in report["textures"])==20
scene8=[row for row in report["textures"] if row["stage"]=="8"]
assert len(scene8)==13 and sum(t["file"]=="sharedassets6.assets" for t in scene8)==6
assert sum(t["file"]=="sharedassets7.assets" for t in scene8)==1
assert set(LEVEL70_FILES)=={f"sharedassets{i}.assets" for i in (16,17,22,37,52,56,59,65,66,69,70)}
scene70=[row for row in report["textures"] if row["stage"]=="70"]
assert Counter(t["file"] for t in scene70)=={
    "sharedassets16.assets":1,"sharedassets17.assets":14,"sharedassets22.assets":1,"sharedassets66.assets":4,"sharedassets65.assets":11}
assert all(t["skip"]>0 and t["before_bytes"]>t["after_bytes"] for t in scene70)
assert sum(t["rgba8_bytes"] for t in scene70)==39_845_860
post=[row for row in report["textures"] if row["stage"]=="296/288"]
assert Counter(t["file"] for t in post)=={"sharedassets281.assets":6,"sharedassets288.assets":1,"sharedassets266.assets":2}
assert all(t["skip"]>0 and t["after_bytes"]<t["before_bytes"] for t in post)
assert report["rgba8_bytes"]-sum(t["rgba8_bytes"] for t in post)==379_191_668
for name in POST_FILES:
    slot,_,start,length,_=location(name)
    assert slot==OPTIONAL.index(name if name in ("sharedassets288.assets","sharedassets266.assets") else "shared307.bin")
    assert sum(i==slot and start<=at<start+length for i,at,_,_ in rows)==6*sum(t["file"]==name for t in post)
for name in LEVEL70_FILES:
    slot,_,start,length,_=location(name)
    assert slot==OPTIONAL.index(name if name=="sharedassets65.assets" else "shared307.bin")
    count=sum(i==slot and start<=at<start+length for i,at,_,_ in rows)
    assert count==6*sum(t["file"]==name for t in scene70)
assert sum(row["stage"]=="304" for row in report["textures"])==102
assert all(max(row["mobile"])<=512 for row in report["textures"])
assert sum(row["rgba8_bytes"] for row in report["textures"] if row["stage"]=="304")<140_000_000
with tempfile.TemporaryDirectory() as d:
    exe=Path(d)/"mips"
    subprocess.run([BIN/"clang.exe","--target=aarch64-linux-android28","-O2","-fno-stack-protector",
        "-I",ROOT,"-I",out,"-static","-nostdlib","-Wl,-e,apply,--image-base=0x4000000",
        "-x","c","-","-o",exe],input=code,text=True,check=True)
    elf=lief.parse(str(exe))
    u=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
    u.mem_map(0x4000000,0x100000)
    for seg in elf.segments:
        if seg.type==lief.ELF.Segment.TYPE.LOAD:u.mem_write(seg.virtual_address,bytes(seg.content))
    base,stop=0x8000000,0x40ff000
    max_bytes=max((GAME/SUPPLIED[OPTIONAL[i]][0]).stat().st_size for i in {r[0] for r in rows})
    u.mem_map(base,(max_bytes+4095)&~4095)
    def run(slot,length):
        for reg,val in ((UC_ARM64_REG_X0,slot),(UC_ARM64_REG_X1,base),(UC_ARM64_REG_X2,length),
                        (UC_ARM64_REG_SP,stop-4096),(UC_ARM64_REG_LR,stop)):u.reg_write(reg,val)
        u.emu_start(elf.entrypoint,stop,count=500000)
        assert u.reg_read(UC_ARM64_REG_PC)==stop
        return u.reg_read(UC_ARM64_REG_X0)&0xffffffff
    assert run(5,0)==0
    assert {r[0] for r in rows}=={1,4,8,OPTIONAL.index("sharedassets1.assets"),OPTIONAL.index("sharedassets65.assets"),OPTIONAL.index("sharedassets288.assets"),OPTIONAL.index("sharedassets266.assets")}
    for slot in sorted({r[0] for r in rows}):
        changes=[r for r in rows if r[0]==slot]
        path,sha=SUPPLIED[OPTIONAL[slot]]
        file=GAME/path
        assert digest(file)==sha
        size=file.stat().st_size
        with file.open("rb") as src:
            for off in range(0,size,1<<22):u.mem_write(base+off,src.read(1<<22))
        last=changes[-1][1]
        def image_hash():
            h=hashlib.sha256()
            for off in range(0,size,1<<22):h.update(u.mem_read(base+off,min(1<<22,size-off)))
            return h.hexdigest()
        assert run(slot,last+3)==0xffffffff
        assert image_hash()==sha
        before=bytes(u.mem_read(base+last,4))
        u.mem_write(base+last,b"\xff"*4)
        assert run(slot,size)==0xffffffff
        u.mem_write(base+last,before)
        assert image_hash()==sha
        assert run(slot,size)==len(changes)
        # Compare every byte, including the unchanged metadata in the archive.
        with file.open("rb") as src:
            for off in range(0,size,1<<22):
                expected=bytearray(src.read(1<<22))
                for _,at,old,new in changes:
                    if off<=at<off+len(expected):
                        assert struct.unpack_from("<I",expected,at-off)[0]==old
                        struct.pack_into("<I",expected,at-off,new)
                assert u.mem_read(base+off,len(expected))==expected
        for name in FILES:
            index,_,start,length,_=location(name)
            if index!=slot:continue
            actual=bytes(u.mem_read(base+start,length))
            src=UnityPy.Environment().load_file(io.BytesIO(actual),name=name)
            for row in report["textures"]:
                if row["file"]==name:
                    t=src.objects[row["id"]].read()
                    assert [t.m_Width,t.m_Height]==row["mobile"] and max(row["mobile"])<=512
                    assert t.m_CompleteImageSize==t.m_StreamData.size==row["after_bytes"]
        assert digest(file)==sha
        print(OPTIONAL[slot],len(changes)//6,"ARM64 atlas selections verified, short read and mismatch refused, originals intact")
print("Verified all",len(rows),"metadata fields, unchanged surrounding bytes and unrelated stream slot")
