"""Build the Android bootstrap and run exactly its AArch64 core on the PC."""
import argparse, hashlib, json, struct, subprocess, secrets
from pathlib import Path
import lief
from unicorn import Uc, UcError, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_SP, UC_ARM64_REG_PC, UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3
from build import CC, BIN, ROOT, OUT, MODULES

import os
B = OUT / ("coverage" if os.environ.get("ORI_COVERAGE")=="1" else "boot")
# The Android loader places native code and its heap above the mapped PE
# images. Address-based tie breakers in Unity sorting depend on that order.
NATIVE_BASE = 0x400000000
SRC = ROOT / "android"
FLAGS = [*CC, "-mno-outline-atomics", "-ffreestanding", "-fno-stack-protector"]
GAME = Path(r"D:\SteamLibrary\steamapps\common\Ori and the Will of the Wisps")


METADATA="oriwotw_Data/il2cpp_data/Metadata/global-metadata.dat"
META_SHA="c3704eeaab71f0199cfda92dd209799a168bf0f9229e8eb8becd0446d52b35be"
META_BASE=0x170000000
SETTINGS="oriwotw_Data/globalgamemanagers"
SETTINGS_SHA="86e39b4f7b7ef28e2ec1a1c006428e9ad614fd928633adfa043d8a46b3db4984"
PAYLOADS={**MODULES,"metadata":(METADATA,META_SHA,META_BASE,0),"settings":(SETTINGS,SETTINGS_SHA,0,0)}

# Same order as record_unity in host.c. Both Android checks consume this schema.
BOOT_STATS=(
    "settings_queries","config_opens","config_bytes","message_count","info_bytes",
    "assembly_entered","assembly_attached","assembly_relocs","assembly_symbols",
    "internal_returns","runtime_started","runtime_returned","assembly_returns",
    "locale_requests","assembly_fingerprint","metadata_views","metadata_bytes","runtime_result","worker_count","worker_runs","worker_switches","settings_bytes",
)

def compile_core():
    B.mkdir(parents=True, exist_ok=True)
    sources = sorted((OUT/"main").glob("*.c"))
    if not sources:
        raise SystemExit("Run tools/build.py first")
    launcher = B/"launcher.o"
    if not launcher.exists() or max(s.stat().st_mtime for s in sources + [OUT/"main/funcs.h"]) > launcher.stat().st_mtime:
        objects=[]
        for src in sources:
            obj = B/(src.stem+".o")
            subprocess.run([*FLAGS, "-c", src, "-o", obj], check=True)
            objects.append(obj)
        subprocess.run([BIN/"ld.lld.exe","-r","-o",launcher,*objects],check=True)
    subprocess.run([*CC, "-mno-outline-atomics", "-c", SRC/"boot.c", "-o", B/"boot.o",
                    "-fno-stack-protector"],check=True)
    subprocess.run([*FLAGS,"-static","-nostdlib","-Wl,-e,boot_start",B/"boot.o",launcher,
                    SRC/"offline.c","-o",B/"offline"],check=True)


def run(raw, expected=1, unity=None):
    program=B/("offline-unity" if unity else "offline")
    elf=lief.parse(str(program))
    uc=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
    if unity:
        end=max(seg.virtual_address+seg.virtual_size for seg in elf.segments
                if seg.type==lief.ELF.Segment.TYPE.LOAD)
        uc.mem_map(NATIVE_BASE,(end-NATIVE_BASE+4095)&~4095)
    else:
        uc.mem_map(0x200000,0x7e00000)
    for seg in elf.segments:
        if seg.type == lief.ELF.Segment.TYPE.LOAD:
            with program.open("rb") as stream:
                stream.seek(seg.file_offset)
                for offset in range(0,seg.physical_size,4194304):
                    uc.mem_write(seg.virtual_address+offset,stream.read(min(4194304,seg.physical_size-offset)))
    uc.mem_map(0x140000000,0xa3000)
    if unity:
        def protect(cpu,addr,size,ctx):
            p,n,mode=[cpu.reg_read(r) for r in (UC_ARM64_REG_X0,UC_ARM64_REG_X1,UC_ARM64_REG_X2)]
            cpu.mem_protect(p,n,{1:0,2:1,4:3}[mode])
        where=elf.get_symbol("host_pages").value
        uc.hook_add(UC_HOOK_CODE,protect,begin=where,end=where)
        def entropy(cpu,addr,size,ctx):
            p,n=cpu.reg_read(UC_ARM64_REG_X0),cpu.reg_read(UC_ARM64_REG_X1)
            if n>1048576: raise RuntimeError("Unexpected entropy size")
            if n: cpu.mem_write(p,secrets.token_bytes(n))
        where=elf.get_symbol("host_random").value
        uc.hook_add(UC_HOOK_CODE,entropy,begin=where,end=where)
        data=(GAME/METADATA).read_bytes()
        if hashlib.sha256(data).hexdigest()!=META_SHA: raise ValueError(METADATA)
        uc.mem_map(META_BASE,(len(data)+4095)&~4095,1)
        uc.mem_write(META_BASE,data)
        settings=elf.get_symbol("settings_input")
        if settings is not None:
            cfg=(GAME/SETTINGS).read_bytes()
            if hashlib.sha256(cfg).hexdigest()!=SETTINGS_SHA: raise ValueError(SETTINGS)
            addr=(META_BASE+len(data)+65535)&~65535
            uc.mem_map(addr,(len(cfg)+4095)&~4095,1)
            uc.mem_write(addr,cfg)
            uc.mem_write(settings.value,struct.pack("<Q",addr))
        for name in ("unityplayer","gameassembly"):
            file,digest,base,_=MODULES[name]
            data=(GAME/file).read_bytes()
            if hashlib.sha256(data).hexdigest()!=digest: raise ValueError(file)
            header=struct.unpack_from("<I",data,60)[0]
            sections,optional=struct.unpack_from("<H12xH",data,header+6)
            size=struct.unpack_from("<I",data,header+80)[0]
            uc.mem_map(base,size)
            uc.mem_write(base,data[:0x400])
            for i in range(sections):
                vsize,va,raw_size,offset=struct.unpack_from("<4I",data,header+24+optional+40*i+8)
                n=min(raw_size,vsize)
                if n: uc.mem_write(base+va,data[offset:offset+n])
    uc.mem_map(0x8000000,0x400000)
    uc.mem_write(0x8000000,raw)
    uc.mem_write(0x8100000,struct.pack("<4Q",134123456789012345,3123456789,7000,7001))
    uc.reg_write(UC_ARM64_REG_SP,0x83ffff0)
    regs=[UC_ARM64_REG_X0,UC_ARM64_REG_X1,UC_ARM64_REG_X2,UC_ARM64_REG_X3]
    for r,v in zip(regs,[0x8000000,len(raw),0x8100000]): uc.reg_write(r,v)
    if unity and os.environ.get("ORI_TRACE_IO")=="1":
        def trace_io(cpu,addr,size,label):
            p=cpu.reg_read(UC_ARM64_REG_X0)
            def q(ptr): return int.from_bytes(cpu.mem_read(ptr,8),"little")
            try:
                a,b,d,e=[q(p+x) for x in [8,16,64,72]]
                sp=q(p+32)
                extra=""
                if label.endswith("CreateFileW") or label.endswith("LoadLibraryW"):
                    extra=bytes(cpu.mem_read(a,260)).decode("utf-16le","ignore").split(chr(0))[0]
                elif label=="F_1611fa5d8": extra=hex(q(a+24)&0xffffffff)
                elif label.endswith("DuplicateHandle"): extra=str([q(sp+i) for i in (40,48,56)])
                print(label,hex(q(sp)),hex(a),hex(b),hex(d),hex(e),extra,flush=True)
            except UcError: pass
        names=["F_1611fa5d8","F_1611fee2c","F_1611ee5c0","F_1611d5364"]
        names+=["I_kernel32_dll_"+n for n in ["LoadLibraryW","CreateFileW","DuplicateHandle","CloseHandle","GetStdHandle","SetStdHandle","WriteFile"]]
        for label in names:
            a=elf.get_symbol(label).value
            uc.hook_add(UC_HOOK_CODE,trace_io,user_data=label,begin=a,end=a)
    stop=elf.get_symbol("boot_stop").value
    try:
        # A wall-clock deadline avoids instrumenting every instruction in Unity.
        if not unity:
            uc.emu_start(elf.entrypoint,stop,count=12_000_000)
        else:
            pc=elf.entrypoint
            for part in range(32):
                uc.emu_start(pc,stop,timeout=15_000_000)
                pc=uc.reg_read(UC_ARM64_REG_PC)
                if pc==stop: break
                sym=elf.get_symbol("state").value
                fn=int.from_bytes(uc.mem_read(sym+488,8),"little")
                counts={k:int.from_bytes(uc.mem_read(elf.get_symbol(k).value,4),"little") for k in
                        ("assembly_returns","indirect_returned","locale_requests","runtime_started","log_size")}
                current="ARM64"
                print("Progress",hex(pc),current,hex(fn),counts,flush=True)
    except UcError as e:
        raise RuntimeError(f"{e} at PC={uc.reg_read(UC_ARM64_REG_PC):x}") from e
    if uc.reg_read(UC_ARM64_REG_PC)!=stop: raise RuntimeError("Execution budget reached")
    code,ptr,at,extra=[uc.reg_read(r) for r in regs]
    msg=bytes(uc.mem_read(ptr,128)).split(b"\0")[0].decode()
    result=dict(status=code,detail=msg,at=hex(at),extra=hex(extra))
    if unity:
        if code==2:
            cpu=elf.get_symbol("state").value
            result["arguments"]=[hex(int.from_bytes(uc.mem_read(cpu+off,8),"little")) for off in (8,16,64,72)]
        if code==2 and msg in ("user32.dll!MessageBoxA","user32.dll!MessageBoxW"):
            cpu=elf.get_symbol("state").value
            for offset,key in [(16,"message"),(64,"caption")]:
                address=int.from_bytes(uc.mem_read(cpu+offset,8),"little")
                if not address: continue
                step=2 if msg.endswith("W") else 1
                data=bytearray()
                for i in range(2048):
                    part=uc.mem_read(address+step*i,step)
                    if not any(part): break
                    data.extend(part)
                result[key]=data.decode("utf-16le" if step==2 else "cp1252","replace")
        if code==2 and extra and msg.split("!")[-1] in {
            "CreateFileW","GetFileAttributesExW","GetFileAttributesW","FindFirstFileW",
            "GetFullPathNameW","SetCurrentDirectoryW","LoadLibraryW","CreateDirectoryW",
            "DeleteFileW","MoveFileExW","RemoveDirectoryW"}:
            path=bytearray()
            for pos in range(512):
                ch=uc.mem_read(extra+2*pos,2)
                if ch==b"\0\0": break
                path.extend(ch)
            result["guest_path"]=path.decode("utf-16le","replace")
        for k in ("init_started","init_finished","unity_entered","indirect_returned",
                  "checkpoint_returned","log_size",*BOOT_STATS):
            if k=="assembly_fingerprint": continue
            result[k]=int.from_bytes(uc.mem_read(elf.get_symbol(k).value,4),"little")
        result["assembly_fingerprint"]=int.from_bytes(uc.mem_read(elf.get_symbol("assembly_fingerprint").value,8),"little")
        result["last_lookup"]=bytes(uc.mem_read(elf.get_symbol("last_lookup").value,260)).split(b"\0")[0].decode("ascii")
        if result["log_size"]>256*1024: raise RuntimeError("Unexpected guest log length")
        (B/"engine.log").write_bytes(uc.mem_read(elf.get_symbol("engine_log").value,result["log_size"]))
        length=elf.get_symbol("console_length")
        if length is not None:
            n=int.from_bytes(uc.mem_read(length.value,4),"little")
            if n>2048: raise RuntimeError("Invalid console buffer length")
            (B/"console.log").write_bytes(uc.mem_read(elf.get_symbol("console_tail").value,n))
        count=min(131072,result["indirect_returned"])
        if count:
            trace=uc.mem_read(elf.get_symbol("engine_trace").value,count*4)
            (B/"cpu-trace.bin").write_bytes(trace)
    print(result)
    if expected is not None and code!=expected: raise SystemExit(1)
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--game",type=Path,default=GAME)
    args=p.parse_args()
    raw=(args.game/MODULES["main"][0]).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=MODULES["main"][1]: raise SystemExit("Build mismatch")
    compile_core()
    report={"arm64_pc":run(raw),"truncated":run(raw[:512],5),"invalid_pe":run(raw[:60]+bytes(4)+raw[64:],5)}
    (B/"test.json").write_text(json.dumps(report,indent=2),encoding="utf8")


