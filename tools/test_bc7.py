"""Compare ARM64 BC7 paths with deterministic, synthetic texture blocks."""
import hashlib,subprocess,struct,random
from boot import BIN,FLAGS,OUT,GAME,MODULES,NATIVE_BASE,SRC
from mobile_unity import mobile
import lief
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_BLOCK
from unicorn.arm64_const import UC_ARM64_REG_X0,UC_ARM64_REG_SP,UC_ARM64_REG_LR,UC_ARM64_REG_PC

exe=mobile/"test-textures"
subprocess.run([*FLAGS,"-nostdlib","-static","-Wl,-e,ori_bc7,--gc-sections,--defsym,bad_jump=0",
                f"-Wl,--image-base={NATIVE_BASE:#x}",mobile/"textures.o",SRC/"offline.c","-o",exe],check=True)
elf=lief.parse(str(exe))
u=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
segs=[s for s in elf.segments if s.type==lief.ELF.Segment.TYPE.LOAD]
end=max(s.virtual_address+s.virtual_size for s in segs)
u.mem_map(NATIVE_BASE,(end-NATIVE_BASE+4095)&~4095)
for s in segs:u.mem_write(s.virtual_address,bytes(s.content))
# Reference reads its immutable decoder constants. No scene, sound or image is loaded.
file,digest,base,_=MODULES["unityplayer"]
data=(GAME/file).read_bytes()
assert hashlib.sha256(data).hexdigest()==digest
pe=struct.unpack_from("<I",data,60)[0]
num,opt=struct.unpack_from("<H12xH",data,pe+6)
u.mem_map(base,struct.unpack_from("<I",data,pe+80)[0],1)
for i in range(num):
    n,offset,size,start=struct.unpack_from("<4I",data,pe+24+opt+40*i+8)
    u.mem_write(base+offset,data[start:start+min(n,size)])
ctx,stack,src,dst,stop=0x8000000,0x8010008,0x8020003,0x8100040,0x83ff000
u.mem_map(ctx,0x400000)
def address(name):return elf.get_symbol(name).value
def decode(name,blocks,w,h,pitch):
    u.mem_write(ctx,bytes(1024))
    u.mem_write(ctx,struct.pack("<10Q",0,w,h,123,stack,456,789,159,pitch,src))
    u.mem_write(stack+40,struct.pack("<Q",dst))
    u.mem_write(src,blocks)
    size=h*16*pitch+max(0,4*w-pitch)*4+128
    u.mem_write(dst-64,b"\xaa"*size)
    u.reg_write(UC_ARM64_REG_SP,stop-16)
    u.reg_write(UC_ARM64_REG_X0,ctx)
    u.reg_write(UC_ARM64_REG_LR,stop)
    u.emu_start(address(name),stop,timeout=10000000)
    assert u.reg_read(UC_ARM64_REG_PC)==stop
    assert struct.unpack("<5Q",u.mem_read(ctx+24,40))==(123,stack+8,456,789,159)
    assert u.mem_read(src,len(blocks))==blocks
    out=bytes(u.mem_read(dst-64,size))
    assert out[:64]==out[-64:]==b"\xaa"*64
    return out
def compare(blocks,w,h,pitch):
    ref=decode("F_160768840",blocks,w,h,pitch)
    fast=decode("ori_bc7",blocks,w,h,pitch)
    if ref!=fast:
        diffs=[(i-64,x,y) for i,(x,y) in enumerate(zip(ref,fast)) if x!=y]
        raise AssertionError((w,h,pitch,len(diffs),diffs[:8]))
def count(u,addr,size,totals):totals[0]+=size//4
randoms=random.Random(7343)
def block(mode):
    data=bytearray(randoms.randbytes(16))
    data[0]=(data[0] & (0xfe<<mode)) | (1<<mode)
    return bytes(data)
for mode in range(8):
    compare(b"".join(block(mode) for _ in range(16*32)),16,32,67)
    print("BC7 mode",mode,"passed",flush=True)
compare(bytes(16),1,1,4)
compare(block(6)*6,3,2,12)
compare(block(5)*2,2,1,4) # overlapping rows -> reference fallback
assert int.from_bytes(u.mem_read(address("ori_bc7_blocks"),8),"little")==4103
totals=[0]
hook=u.hook_add(UC_HOOK_BLOCK,count,totals)
u.ctl_flush_tb()
sample=b"".join(block(mode) for mode in range(8))
decode("F_160768840",sample,8,1,32)
old=totals[0]
totals[0]=0
decode("ori_bc7",sample,8,1,32)
print("ARM64 instructions for eight synthetic blocks, reference",old,"fast",totals[0])
assert 0<totals[0]<old
print("4103 fast blocks and 2 fallback blocks passed, bit-exact RGBA8 and guards")
