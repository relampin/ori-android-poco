"""Exercise ARM64 compatibility functions directly, without starting Unity."""
import struct
import lief
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_PC, UC_ARM64_REG_SP, UC_ARM64_REG_X0
from unicorn.arm64_const import UC_ARM64_REG_D0
from boot import B,NATIVE_BASE,GAME,OUT
import sys
if "--next" in sys.argv: B=OUT/"next"
if "--coverage" in sys.argv: B=OUT/"coverage"
if "--managed" in sys.argv:
    # This freestanding ELF has no Bionic, render queue or timings.
    # Compile the same guest entry points without Android-only host hooks.
    # Use the small verified fixture for game imports; no scene files needed.
    import subprocess
    from boot import FLAGS,SRC
    src=OUT/"coverage"
    B=OUT/"check-live"
    B.mkdir(exist_ok=True)
    module=OUT/"managed/unity-mobile/textures.o" if "--mobile" in sys.argv else (OUT/"managed/unity-opt/code.o" if "--optimized" in sys.argv else src/"unity/code.o")
    offline_module=B/"guest-compat.o"
    subprocess.run([*FLAGS,"-DLOAD_UNITY","-DPOCO_SCENE","-DAK_OFFLINE",
                    "-I",OUT/"dx-android/gen","-I",src/"unity","-c",SRC/"boot.c",
                    "-o",offline_module],check=True)
    builtins=subprocess.check_output([*FLAGS[:2],"-print-libgcc-file-name"],text=True).strip()
    # Keep the real file reader and LRU, substituting only the OS page-release request.
    probe=r"""
#include <stdint.h>
#include <sys/mman.h>
#include "cpu.h"
#include "scene.h"
#include "managed/scene_window.h"
const uint64_t test_cpu_size=sizeof(CPU);
extern void I_unityplayer_dll_UnityMain(CPU *);
void test_unity_entry(uint64_t arg) {
    CPU c={0};
    c.rcx=0x140000000ull;
    c.r8=arg;
    c.stack_lo=0xf008000;
    c.stack_hi=0xf00a000;
    c.rsp=0xf009000;
    I_unityplayer_dll_UnityMain(&c);
}
unsigned hint_count,invalid_hint;
// Synthetic clock-polling worker local to the ARM64 test binary.
extern void I_kernel32_dll_GetTickCount64(void *);
extern void host_delay(uint64_t);
void test_clock_spin(void *cpu){
    for(int j=0;j<80;j++){
        host_delay(40000);
        I_kernel32_dll_GetTickCount64(cpu);
    }
    *(uint64_t*)cpu=73;
}
extern void I_kernel32_dll_TryEnterCriticalSection(void *);
extern void I_kernel32_dll_LeaveCriticalSection(void *);
extern void I_kernel32_dll_WakeConditionVariable(void *);
extern void I_kernel32_dll_WakeAllConditionVariable(void *);
extern void I_kernel32_dll_SwitchToThread(void *);
void test_condition_wake(uint64_t *cpu){
    uint64_t section=cpu[1],cv=section+48;
    I_kernel32_dll_TryEnterCriticalSection(cpu);
    if(!*cpu){*cpu=0;return;}
    cpu[1]=cv;
    if(*(uint32_t *)(section+56))I_kernel32_dll_WakeAllConditionVariable(cpu);
    else I_kernel32_dll_WakeConditionVariable(cpu);
    // The resumed waiter must yield until this thread actually leaves the CS.
    I_kernel32_dll_SwitchToThread(cpu);
    cpu[1]=section;
    I_kernel32_dll_LeaveCriticalSection(cpu);
    *cpu=42;
}
unsigned evicted[256];
int madvise(void *addr,size_t length,int action){
    uintptr_t base=(uintptr_t)scene_inputs[SHARED_307];
    uintptr_t offset=(uintptr_t)addr-base;
    unsigned size=scene_sizes[SHARED_307];
    if(!base || offset>=size || offset%TILE_SIZE || action!=MADV_DONTNEED ||
        length!=(size-offset>TILE_SIZE?TILE_SIZE:size-offset))invalid_hint++;
    else if(hint_count<256)evicted[hint_count++]=offset/TILE_SIZE;
    else invalid_hint++;
    return -1; // ReadFile still has to succeed when the hint is rejected.
}
"""
    subprocess.run([*FLAGS,"-I",SRC,"-x","c","-","-c","-o",B/"window-probe.o"],input=probe,text=True,check=True)
    subprocess.run([*FLAGS,"-static","-nostdlib","-Wl,-e,boot_start",f"-Wl,--image-base={NATIVE_BASE:#x}",
                    offline_module,src/"launcher.o",module,src/"unity/tables.o",
                    src/"assembly/assembly.o",B/"window-probe.o",SRC/"offline.c",builtins,"-o",B/"offline-unity"],check=True)

elf=lief.parse(str(B/"offline-unity"))
if elf is None: raise SystemExit("Build the ARM64 test with tools/unity_boot.py first")
uc=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
end=max(seg.virtual_address+seg.virtual_size for seg in elf.segments if seg.type==lief.ELF.Segment.TYPE.LOAD)
uc.mem_map(NATIVE_BASE,(end-NATIVE_BASE+4095)&~4095)
uc.mem_map(0xf000000,0x1000000)
for seg in elf.segments:
    if seg.type==lief.ELF.Segment.TYPE.LOAD:
        uc.mem_write(seg.virtual_address,bytes(seg.content))
ctx,stop=0xf000000,0xff00000
def call(name,a=0,b=0,d=0,e=0,stack=(),dll="kernel32"):
    # CPU starts with the x64 GPRs in encoding order.
    rsp=ctx+0x9000
    uc.mem_write(ctx,struct.pack("<10Q",0,a,b,0,rsp,0,0,0,d,e))
    uc.mem_write(rsp+40,struct.pack("<4Q",*stack,*([0]*(4-len(stack)))))
    uc.reg_write(UC_ARM64_REG_SP,0xfffffe0)
    uc.reg_write(UC_ARM64_REG_LR,stop)
    uc.reg_write(UC_ARM64_REG_X0,ctx)
    uc.emu_start(elf.get_symbol(f"I_{dll}_dll_"+name).value,stop,count=50000)
    assert uc.reg_read(UC_ARM64_REG_PC)==stop, name
    return int.from_bytes(uc.mem_read(ctx,8),"little")

if "--managed" in sys.argv:
    ptr=ctx+0x8000
    # Seed the same FILETIME and monotonic origin as boot.run without loading a scene.
    def check_filetime():
        from unicorn import UC_HOOK_CODE
        size=struct.unpack("<Q",uc.mem_read(elf.get_symbol("test_cpu_size").value,8))[0]
        platform=elf.get_symbol("state").value+size
        saved=bytes(uc.mem_read(platform,16))
        epoch,origin=134123456789012345,3123456789
        uc.mem_write(platform,struct.pack("<QQ",epoch,origin))
        clock=elf.get_symbol("host_ticks").value
        def read_clock(u,pc,size,data):
            u.reg_write(UC_ARM64_REG_X0,origin+ns)
            u.reg_write(UC_ARM64_REG_PC,u.reg_read(UC_ARM64_REG_LR))
        hook=uc.hook_add(UC_HOOK_CODE,read_clock,begin=clock,end=clock)
        try:
            for ns,expected in [(0,0),(2_000_000_000,20_000_000),(2_000_000_099,20_000_000),
                                (2_000_000_100,20_000_001),(600_000_000_000,6_000_000_000)]:
                uc.mem_write(ptr-8,b"!"*24)
                call("GetSystemTimeAsFileTime",ptr)
                elapsed=struct.unpack("<Q",uc.mem_read(ptr,8))[0]-epoch
                assert elapsed==expected,(ns,elapsed,expected)
                assert bytes(uc.mem_read(ptr-8,8))==bytes(uc.mem_read(ptr+8,8))==b"!"*8
        finally:
            uc.hook_del(hook)
            uc.mem_write(platform,saved)
        print("ARM64 FILETIME passed boot origin, 2 s = 20000000 ticks, 100 ns precision and 64-bit elapsed time")
    check_filetime()
    def check_virtual_identity():
        buf,size=ptr+128,ptr+256
        for dll,func,codec,label,err in [
                ("advapi32","GetUserNameW","utf-16-le","Player",122),
                ("advapi32","GetUserNameA","ascii","Player",122),
                ("kernel32","GetComputerNameW","utf-16-le","ANDROID",111)]:
            assert elf.get_symbol("I_"+dll+"_dll_"+func),func
            required=len(label)+1
            result=required-(func=="GetComputerNameW")
            exact=(label+"\0").encode(codec)
            def invoke(dest,n):
                uc.mem_write(size,struct.pack("<II",n,0xabcdef01))
                ok=call(func,dest,size,dll=dll)
                count,guard=struct.unpack("<II",uc.mem_read(size,8))
                assert guard==0xabcdef01
                return ok,count
            for dest,n in [(0,0),(buf,0),(buf,required-1)]:
                uc.mem_write(buf-4,b"!"*48)
                assert invoke(dest,n)==(0,required) and call("GetLastError")==err
                assert uc.mem_read(buf-4,48)==b"!"*48
            assert not call(func,buf,0,dll=dll) and call("GetLastError")==87
            for n in (required,99):
                assert invoke(buf,n)==(1,result)
                assert uc.mem_read(buf-4,8+len(exact))==b"!!!!"+exact+b"!!!!"
        print("ARM64 virtual Player and ANDROID names, A/W count units, short buffers and guard bytes passed")
    check_virtual_identity()
    def check_messages():
        source,args,ap,dst=ptr+512,ptr+800,ptr+880,ptr+912
        def wide_at(p,s):
            uc.mem_write(p,(s+"\0").encode("utf-16-le"))
            return p
        def fmt(flags=0x500,cap=0,argv=ap):
            return call("FormatMessageW",flags,source,0,0,(dst,cap,argv))
        wide_at(source,"%1!s! %2!s! (%3!u!.%4!u!.%5!u!)%6!s!")
        uc.mem_write(args,struct.pack("<6Q",wide_at(ptr,"OS"),wide_at(ptr+50,"á"),10,0,0xabcd000000004a65,wide_at(ptr+90," 64")))
        uc.mem_write(ap,struct.pack("<Q",args))
        uc.mem_write(dst,b"\0"*8)
        expected="OS á (10.0.19045) 64"
        assert fmt()==len(expected),"FROM_STRING with a Win64 va_list and automatic allocation"
        out=int.from_bytes(uc.mem_read(dst,8),"little")
        assert out and bytes(uc.mem_read(out,len(expected)*2+2)).decode("utf-16-le")==expected+"\0"
        assert call("LocalFree",out)==0
        wide_at(source,"%3!#x! %1 %% %3!03u!%0end")
        expected="0xa OS % 010"
        uc.mem_write(dst,b"!"*80)
        assert fmt(0x2400,len(expected),args)==0 and call("GetLastError")==122
        assert bytes(uc.mem_read(dst,80))==b"!"*80
        assert fmt(0x2400,len(expected)+1,args)==len(expected)
        assert bytes(uc.mem_read(dst,len(expected)*2+2)).decode("utf-16-le")==expected+"\0"
        assert bytes(uc.mem_read(dst+len(expected)*2+2,2))==b"!!"
        wide_at(source,"%1!s!")
        assert not fmt(0x500,0,0) and call("GetLastError")==87
        assert fmt(0x600,10,0)==5 and bytes(uc.mem_read(dst,10)).decode("utf-16-le")=="%1!s!"
        assert call("FormatMessageW",0x1200,0,5,0,(dst,40,0))==len("Access denied.")
        print("ARM64 FormatMessageW passed Win64 va_list, argument array, UTF-16, allocation, bounds and system message")
    check_messages()
    def modex(flags,name=0,out=ptr):
        return call("GetModuleHandleExW",flags,name,out)
    def handle():
        return struct.unpack("<Q",uc.mem_read(ptr,8))[0]
    base=call("GetModuleHandleW")
    assert base==0x140000000
    uc.mem_write(ptr-8,b"!"*24)
    for bad in (3,7,8):
        assert not modex(bad) and call("GetLastError")==87
    assert not modex(0,0,0) and call("GetLastError")==87
    assert not modex(4) and call("GetLastError")==87
    assert not modex(4,base-1) and call("GetLastError")==126 and not handle()
    assert modex(4,base+0x1000) and handle()==base
    assert modex(6,base) and handle()==base
    assert call("FreeLibrary",base) and not call("FreeLibrary",base)
    assert call("RtlPcToFileHeader",base+0x1000,ptr)==base and handle()==base
    assert modex(0) and handle()==base and call("FreeLibrary",base)
    uc.mem_write(ptr+32,"kernel32.dll\0".encode("utf-16le"))
    assert modex(2,ptr+32) and handle()==call("GetModuleHandleW",ptr+32)!=0
    assert bytes(uc.mem_read(ptr-8,8))==bytes(uc.mem_read(ptr+8,8))==b"!"*8
    # Mirror the registered module pointers without launching Unity or DllMain.
    unity_slot=elf.get_symbol("module").value
    entered=elf.get_symbol("assembly_entered").value
    assert bytes(uc.mem_read(unity_slot,8))==bytes(8) and bytes(uc.mem_read(entered,4))==bytes(4)
    uc.mem_write(unity_slot,struct.pack("<Q",elf.get_symbol("gmod_unityplayer").value))
    uc.mem_write(entered,struct.pack("<I",1))
    for module_base,name in ((0x160000000,"UnityPlayer.dll"),(0x162000000,"GameAssembly.dll")):
        assert modex(4,module_base+0x100) and handle()==module_base
        assert call("RtlPcToFileHeader",module_base+0x100,ptr)==module_base
        uc.mem_write(ptr+32,(name+"\0").encode("utf-16le"))
        assert modex(2,ptr+32) and handle()==module_base
        assert call("FreeLibrary",module_base) and not call("FreeLibrary",module_base)
    uc.mem_write(unity_slot,bytes(8))
    uc.mem_write(entered,bytes(4))
    assert not modex(4,0x160000100) and not handle()
    print("ARM64 module lookup by PC and UTF-16 name, output bounds, flags and reference counting passed")
    # Check the PEB -> parameters -> flags path used in the CRT worker startup.
    uc.reg_write(UC_ARM64_REG_SP,0xfffffe0)
    uc.reg_write(UC_ARM64_REG_LR,stop)
    uc.emu_start(elf.get_symbol("guest_process_block").value,stop,count=2000)
    peb=uc.reg_read(UC_ARM64_REG_X0)
    def word_at(addr):return struct.unpack("<Q",uc.mem_read(addr,8))[0]
    params=word_at(peb+0x20)
    assert word_at(peb+0x10)==0x140000000 and word_at(peb+0x30)==call("GetProcessHeap")
    assert params and not params%16 and word_at(params+8)==1
    assert word_at(params+0x78)==call("GetCommandLineW")
    command="oriwotw.exe" + (" disableAudio=true" if "--managed" in sys.argv else "")
    assert uc.mem_read(call("GetCommandLineA"),len(command)+1)==command.encode()+b"\0"
    if "--managed" in sys.argv:
        argc_ptr=ptr+128
        argv=call("CommandLineToArgvW",call("GetCommandLineW"),argc_ptr,dll="shell32")
        assert argv and struct.unpack("<I",uc.mem_read(argc_ptr,4))[0]==2 and word_at(argv+16)==0
        audio_arg="disableAudio=true\0".encode("utf-16le")
        assert uc.mem_read(word_at(argv+8),len(audio_arg))==audio_arg
        assert not call("LocalFree",argv)
        print("Offline Android request delivered as a separate WwiseBootstrap argument")
        def valid_tail(addr):
            uc.reg_write(UC_ARM64_REG_SP,0xfffffe0)
            uc.reg_write(UC_ARM64_REG_LR,stop)
            uc.reg_write(UC_ARM64_REG_X0,addr)
            uc.emu_start(elf.get_symbol("matches_winmain_tail").value,stop,count=500)
            assert uc.reg_read(UC_ARM64_REG_PC)==stop
            return uc.reg_read(UC_ARM64_REG_X0)
        raw_cmd=call("GetCommandLineW")
        tail=raw_cmd+len("oriwotw.exe ".encode("utf-16le"))
        assert valid_tail(tail) and not valid_tail(0) and not valid_tail(raw_cmd)
        for invalid in ("", "disableAudio", "disableAudio=false", "disableAudio=true extra"):
            uc.mem_write(ptr+256,(invalid+"\0").encode("utf-16le"))
            assert not valid_tail(ptr+256)
        print("WinMain accepts only the configured UTF-16 tail after the executable")
        # A blank first page stands in for Unity. Reaching its image check proves
        # that the real entry accepted the CRT tail without starting the engine.
        from unicorn.arm64_const import UC_ARM64_REG_X1
        def entry_result(arg):
            uc.reg_write(UC_ARM64_REG_SP,0xfffffe0)
            uc.reg_write(UC_ARM64_REG_LR,stop)
            uc.reg_write(UC_ARM64_REG_X0,arg)
            halt=elf.get_symbol("boot_stop").value
            uc.emu_start(elf.get_symbol("test_unity_entry").value,halt,count=5000)
            assert uc.reg_read(UC_ARM64_REG_PC)==halt
            detail=bytes(uc.mem_read(uc.reg_read(UC_ARM64_REG_X1),64)).split(b"\0",1)[0]
            return uc.reg_read(UC_ARM64_REG_X0),detail
        uc.mem_map(0x160000000,4096)
        try:
            assert entry_result(raw_cmd)==(6,b"WinMain arguments")
            assert entry_result(tail)==(5,b"UnityPlayer")
        finally:
            uc.mem_unmap(0x160000000,4096)
        print("UnityMain accepts the CRT tail up to the simulated image boundary, rejects the full command")
    for off,path in [(0x38,"C:\\Games\\"),(0x60,"C:\\Games\\oriwotw.exe"),(0x70,command)]:
        raw=(path+"\0").encode("utf-16le")
        assert struct.unpack("<HH",uc.mem_read(params+off,4))==(len(raw)-2,len(raw))
        assert uc.mem_read(word_at(params+off+8),len(raw))==raw
    # Execute the actual translated check that faulted on the Poco. The optional
    # app-policy helper is isolated so the test needs no Windows or Unity data.
    from unicorn import UC_HOOK_CODE
    def unavailable_policy(u,pc,size,data):
        reg=u.reg_read(UC_ARM64_REG_X0)
        u.mem_write(reg,struct.pack("<Q",0xc0000225))
        u.mem_write(reg+32,struct.pack("<Q",word_at(reg+32)+8))
        u.reg_write(UC_ARM64_REG_PC,u.reg_read(UC_ARM64_REG_LR))
    policy=elf.get_symbol("F_1611fadf8").value
    hook=uc.hook_add(UC_HOOK_CODE,unavailable_policy,begin=policy,end=policy)
    uc.mem_map(0x161709000,4096)
    teb=ctx+0x7000
    uc.mem_write(teb+0x60,struct.pack("<Q",peb))
    uc.mem_write(ctx+384,struct.pack("<Q",teb))
    uc.mem_write(ctx+32,struct.pack("<Q",ctx+0x9008))
    uc.reg_write(UC_ARM64_REG_SP,0xfffffe0)
    uc.reg_write(UC_ARM64_REG_LR,stop)
    uc.reg_write(UC_ARM64_REG_X0,ctx)
    uc.emu_start(elf.get_symbol("F_1611f954c").value,stop,count=3000)
    assert uc.reg_read(UC_ARM64_REG_PC)==stop and word_at(ctx)==1
    assert bytes(uc.mem_read(0x161709420,4))==struct.pack("<I",1)
    uc.mem_unmap(0x161709000,4096)
    uc.hook_del(hook)
    uc.mem_write(ctx+384,bytes(8))
    print("Shared PEB, process parameters and the faulting ARM64 CRT startup check passed")
    import uuid
    guid,dst=ctx+0x8000,ctx+0x8031
    for raw in (bytes(16),bytes(range(16)),b"\xff"*16,uuid.UUID("12345678-abcd-ef01-8203-f0b0a0101122").bytes_le):
        uc.mem_write(guid,raw)
        uc.mem_write(dst-1,b"!"*80)
        for n in (0,38,0xffffffff):
            assert call("StringFromGUID2",guid,dst,n,dll="ole32")==0
            assert uc.mem_read(dst-1,80)==b"!"*80
        assert call("StringFromGUID2",guid,dst,39,dll="ole32")==39
        expected=("{"+str(uuid.UUID(bytes_le=raw)).upper()+"}\0").encode("utf-16le")
        assert uc.mem_read(dst-1,80)==b"!"+expected+b"!"
        assert uc.mem_read(guid,16)==raw
    assert not call("StringFromGUID2",0,dst,39,dll="ole32")
    assert not call("StringFromGUID2",guid,0,39,dll="ole32")
    print("StringFromGUID2 byte order, Unicode, terminator, bounds and null pointers passed")
    # Exercise the actual guest dynamic dispatch, without a real controller.
    from unicorn.arm64_const import UC_ARM64_REG_X1
    label=ctx+0x6200
    uc.mem_write(label,("XInput9_1_0.dll\0").encode("utf-16le"))
    padlib=call("LoadLibraryExW",label)
    assert padlib and call("GetModuleHandleW",label)==padlib
    uc.mem_write(label,b"xinput9_1_0.dll\0")
    assert call("LoadLibraryA",label)==padlib
    for symbol in (b"XInputGetState",b"XInputSetState",b"XInputGetCapabilities"):
        uc.mem_write(label,symbol+b"\0")
        pc=call("GetProcAddress",padlib,label)
        assert pc
        for index in range(5):
            uc.mem_write(ctx,struct.pack("<10Q",0,index,label,0,ctx+0x9000,0,0,0,label,0))
            uc.reg_write(UC_ARM64_REG_SP,0xfffffe0)
            uc.reg_write(UC_ARM64_REG_LR,stop)
            uc.reg_write(UC_ARM64_REG_X0,ctx)
            uc.reg_write(UC_ARM64_REG_X1,pc)
            uc.emu_start(elf.get_symbol("call_ind_slow").value,stop,count=1500)
            assert word_at(ctx)==(1167 if index<4 else 87)
            assert word_at(ctx+32)==ctx+0x9008
            assert bytes(uc.mem_read(label,len(symbol)))==symbol
    assert not call("GetProcAddress",padlib,3) and call("GetLastError")==127
    assert call("FreeLibrary",padlib)
    print("ARM64 XInput resolution, disconnected devices, bounds and untouched state passed")
    uc.mem_write(label,("AkSoundEngine\0").encode("utf-16le"))
    aklib=call("LoadLibraryExW",label)
    assert aklib and aklib!=padlib and call("GetModuleHandleW",label)==aklib
    uc.mem_write(label,b"AkSoundEngine.dll\0")
    assert call("LoadLibraryA",label)==aklib
    import json
    ak=json.loads((OUT/"managed/ak-offline.json").read_text())
    assert ak["managed_exports"]==1110 and ak["available"]>=307 and not ak["backend_initialized"]
    assert ak["results"]["CSharp_Init"]==2 and ak["results"]["CSharp_IsInitialized"]==0
    assert ak["results"].get("CSharp_AkAuxSendValue_GetSizeOf")==16
    for name in ("CSharp_Init","CSharp_IsInitialized","CSharp_RenderAudio__SWIG_0",
                 "CSharp_AkAuxSendValue_GetSizeOf",
                 "CSharp_RegisterGameObjInternal","CSharp_RegisterGameObjInternal_WithName",
                 "CSharp_PostEvent__SWIG_0","CSharp_GetIDFromString__SWIG_0"):
        uc.mem_write(label,name.encode()+b"\0")
        pc=call("GetProcAddress",aklib,label)
        assert 0x7fc000060000<=pc<0x7fc000070000
        uc.mem_write(ctx,struct.pack("<10Q",0,label,0,0,ctx+0x9000,0,0,0,0,0))
        uc.reg_write(UC_ARM64_REG_SP,0xfffffe0)
        uc.reg_write(UC_ARM64_REG_LR,stop)
        uc.reg_write(UC_ARM64_REG_X0,ctx)
        uc.reg_write(UC_ARM64_REG_X1,pc)
        uc.emu_start(elf.get_symbol("call_ind_slow").value,stop,count=1500)
        assert word_at(ctx)==ak["results"][name] and word_at(ctx+32)==ctx+0x9008
    uc.mem_write(label,b"CSharp_missing_control\0")
    assert not call("GetProcAddress",aklib,label) and call("GetLastError")==127
    assert not call("GetProcAddress",aklib,1) and call("FreeLibrary",aklib)
    print("ARM64 Wwise unavailable responses and symbol isolation passed")
    # With the gamepad active, no Windows IME owns or modifies a text buffer.
    sentinel=ctx+0x8800
    uc.mem_write(sentinel,b"untouched")
    for kind in (8,128,2048):
        for buf,size in ((0,0),(sentinel,9)):
            assert call("ImmGetCompositionStringW",0,kind,buf,size,dll="imm32")==0xffffffff
    for op in ("GetContext","AssociateContext","AssociateContextEx","ReleaseContext",
               "GetConversionStatus","SetCompositionStringW","SetOpenStatus"):
        assert not call("Imm"+op,0,sentinel,sentinel,0,dll="imm32")
    assert uc.mem_read(sentinel,9)==b"untouched"
    print("Verified no-composition queries for gamepad input and unchanged IME buffers")
    # Execute the actual ARM64 caller that stopped on the Poco at frame 4317.
    # Only the offline entropy sink is substituted. Android uses arc4random_buf.
    import secrets
    from unicorn import UC_HOOK_CODE
    from unicorn.arm64_const import UC_ARM64_REG_X1
    def provider(name,*args):return call("Crypt"+name,*args,dll="advapi32")
    def fill_random(cpu,pc,size,unused):
        dest=cpu.reg_read(UC_ARM64_REG_X0)
        count=cpu.reg_read(UC_ARM64_REG_X1)
        assert 0<count<=1048576
        cpu.mem_write(dest,secrets.token_bytes(count))
    rng=elf.get_symbol("host_random").value
    hook=uc.hook_add(UC_HOOK_CODE,fill_random,begin=rng,end=rng)
    uc.mem_write(ctx,struct.pack("<10Q",0,0,0,0,ctx+0x9000,0,0,0,0,0))
    uc.reg_write(UC_ARM64_REG_SP,0xfffffe0)
    uc.reg_write(UC_ARM64_REG_LR,stop)
    uc.reg_write(UC_ARM64_REG_X0,ctx)
    uc.emu_start(elf.get_symbol("F_1622c93d0").value,stop,count=50000)
    assert uc.reg_read(UC_ARM64_REG_PC)==stop
    first=int.from_bytes(uc.mem_read(ctx,8),"little")
    assert first and provider("GenRandom",first,32,ctx+2049)
    data=uc.mem_read(ctx+2049,32)
    assert provider("GenRandom",first,32,ctx+2049) and data!=uc.mem_read(ctx+2049,32)
    assert uc.mem_read(ctx+2048,1)==uc.mem_read(ctx+2081,1)==bytes(1)
    assert not provider("GenRandom",first,1,0) and not provider("GenRandom",first,1048577,ctx+2049)
    # Compare actual ARM64 calls to the platform reference with irregular boundaries.
    import hashlib
    hp,buf,lenp,result=ctx+0x8200,ctx+0x21000,ctx+0x8220,ctx+0x8301
    def new_hash(alg):
        assert provider("CreateHash",first,alg,0,0,(hp,))
        return int.from_bytes(uc.mem_read(hp,8),"little")
    assert not provider("CreateHash",first,0xffff,0,0,(hp,))
    assert not provider("CreateHash",first,0x8004,0,0,(0,))
    assert not provider("CreateHash",first,0x8004,9,0,(hp,))
    for alg,reference in [(0x8004,hashlib.sha1),(0x8003,hashlib.md5)]:
        for n in [0,1,3,55,56,57,63,64,65,119,120,127,128,257,783]:
            payload=b"abc" if n==3 else bytes((i*97+1)%256 for i in range(n))
            h=new_hash(alg)
            want=reference(payload).digest()
            assert not provider("HashData",h,0,1,0)
            assert provider("HashData",h,0,0,0)
            for k in range(0,n,41):
                part=payload[k:k+41]
                uc.mem_write(buf,part)
                assert provider("HashData",h,buf,len(part),0)
            for kind,val in ((1,alg),(4,len(want))):
                uc.mem_write(lenp,struct.pack("<I",4))
                assert provider("GetHashParam",h,kind,result,lenp)
                assert int.from_bytes(uc.mem_read(result,4),"little")==val
            assert provider("GetHashParam",h,2,0,lenp)
            assert int.from_bytes(uc.mem_read(lenp,4),"little")==len(want)
            uc.mem_write(result-1,b"!"*22)
            uc.mem_write(lenp,struct.pack("<I",len(want)-1))
            assert not provider("GetHashParam",h,2,result,lenp)
            assert uc.mem_read(result-1,22)==b"!"*22
            for retry in range(2):
                assert provider("GetHashParam",h,2,result,lenp)
                assert uc.mem_read(result-1,len(want)+2)==b"!"+want+b"!"
            assert not provider("HashData",h,buf,1,0)
            assert provider("DestroyHash",h) and not provider("DestroyHash",h)
    handles=[new_hash(0x8003) for _ in range(32)]
    assert len(set(handles))==32 and not provider("CreateHash",first,0x8003,0,0,(hp,))
    assert provider("ReleaseContext",first,0)
    assert not any(provider("DestroyHash",h) for h in handles)
    print("ARM64 SHA-1 and MD5 matched 30 vectors, unaligned output, chunking, size queries, failed writes and context lifetimes passed")
    assert not provider("GenRandom",first,4,ctx+2049) and not provider("ReleaseContext",first,0)
    assert not provider("AcquireContextW",ctx+2048,0,0,1,(8,))
    assert not provider("AcquireContextW",0,0,0,1,(0xf0000000,))
    for variant in ("AcquireContextW","AcquireContextA"):
        assert provider(variant,ctx+2048,0,0,1,(0xf0000000,))
        second=int.from_bytes(uc.mem_read(ctx+2048,8),"little")
        assert second!=first and not provider("GenRandom",first,4,ctx+2049)
        assert provider("ReleaseContext",second,0)
    uc.hook_del(hook)
    print("ARM64 caller at scene 305, temporary provider, entropy bounds, reuse and release passed")
    active=[call("CreateEventA",0,0,1) for _ in range(1152)]
    assert all(active) and len(set(active))==len(active)
    for h in active:
        assert call("WaitForSingleObjectEx",h,0,1)==0
        assert call("CloseHandle",h)
    print("1152 simultaneous events passed")
auto=call("CreateEventA",0,0,1)
assert auto and call("WaitForSingleObject",auto)==0
assert call("WaitForSingleObject",auto)==258
assert call("CloseHandle",auto)
ansi,wide=ctx+4096,ctx+8192
if "--managed" in sys.argv:
    for folder in ("C:/Games/oriwotw_Data/Plugins/","C:\\Games\\oriwotw_Data\\Plugins\\x86_64"):
        uc.mem_write(wide,(folder+"\0").encode("utf-16le"))
        assert call("SetDllDirectoryW",wide)
        expected=folder.replace("/","\\").rstrip("\\")
        assert call("GetDllDirectoryW",0,0)==len(expected)+1
        uc.mem_write(wide,("C:\\Games\\..\\Other\0").encode("utf-16le"))
        assert not call("SetDllDirectoryW",wide) and call("GetLastError")==3
        assert call("GetDllDirectoryW",260,wide)==len(expected)
        assert uc.mem_read(wide,2*len(expected)+2)==(expected+"\0").encode("utf-16le")
    uc.mem_write(wide,b"\0\0")
    assert call("SetDllDirectoryW",wide) and not call("GetDllDirectoryW",260,wide)
    assert call("SetDllDirectoryW",0) and not call("GetDllDirectoryW",260,wide)
    print("Guest DLL path reset, normalization, size and isolation passed")
uc.mem_write(ansi,b"teste\x80\0")
uc.mem_write(wide,"teste\u20ac\0".encode("utf-16le"))
manual=call("CreateEventA",0,1,0,ansi)
again=call("CreateEventW",0,0,1,wide)
assert manual and again and call("GetLastError")==183
assert call("WaitForSingleObject",again)==258
assert call("SetEvent",manual)
assert call("WaitForSingleObject",again)==0 and call("WaitForSingleObject",manual)==0
assert call("CloseHandle",again) and call("ResetEvent",manual)
assert call("WaitForSingleObject",manual)==258 and call("CloseHandle",manual)
uc.mem_write(ansi,b"a"*260+b"\0")
assert not call("CreateEventA",0,0,0,ansi) and call("GetLastError")==123
print("ARM64 events passed: auto reset, manual reset, CP1252/UTF-16, name limit")

# MXCSR follows 16 general registers, 16 XMM registers and the GS base.
values=[1.5,2.5,-1.5,-2.5,0.25,-0.25]
directions=[[2,2,-2,-2,0,-0.0],[1,2,-2,-3,0,-1],
            [2,3,-1,-2,1,-0.0],[1,2,-1,-2,0,-0.0]]
def bits(x):
    return int.from_bytes(struct.pack("<d",x),"little")
for mode,expected in enumerate(directions):
    uc.mem_write(ctx+392,struct.pack("<I",0x1f80|(mode<<13)))
    for x,y in zip(values,expected):
        uc.reg_write(UC_ARM64_REG_X0,ctx)
        uc.reg_write(UC_ARM64_REG_D0,bits(x))
        uc.reg_write(UC_ARM64_REG_LR,stop)
        uc.emu_start(elf.get_symbol("sse_round").value,stop,count=100)
        assert uc.reg_read(UC_ARM64_REG_PC)==stop
        assert uc.reg_read(UC_ARM64_REG_D0)==bits(y),(mode,x,y)
print("ARM64 rounding passed: 24 cases including ties and signed zeros")

uc.mem_write(ansi,b"\xff"*56)
cpus=4 if "--managed" in sys.argv else 1
call("GetSystemInfo",ansi)
assert struct.unpack("<HHIQQQIIIHH",uc.mem_read(ansi,48))==(
    9,0,4096,65536,0x7ffffffeffff,(1<<cpus)-1,cpus,8664,65536,6,0x3a09)
assert uc.mem_read(ansi+48,8)==b"\xff"*8
print("Win64 guest system information passed: layout, CPU, memory and buffer limit")
if "--managed" in sys.argv:
    assert call("GetProcessAffinityMask",0xffffffffffffffff,ansi,wide)
    assert struct.unpack("<Q",uc.mem_read(ansi,8))[0]==15
    assert struct.unpack("<Q",uc.mem_read(wide,8))[0]==15
    self_thread=0xfffffffffffffffe
    assert call("SetThreadAffinityMask",self_thread,2)==15
    assert not call("SetThreadAffinityMask",self_thread,16)
    assert call("SetThreadAffinityMask",self_thread,15)==2
    for api,size in [("GetTimeZoneInformation",172),("GetDynamicTimeZoneInformation",432)]:
        uc.mem_write(ansi,b"\xff"*(size+8))
        assert call(api,ansi)==0
        assert struct.unpack("<i",uc.mem_read(ansi,4))[0]==180
        assert uc.mem_read(ansi+size,8)==b"\xff"*8
        if size==432:
            key="E. South America Standard Time\0".encode("utf-16le")
            assert bytes(uc.mem_read(ansi+172,len(key)))==key
    print("Virtual CPU affinity and current Sao Paulo zone passed")

def write_wide(s):
    uc.mem_write(wide,(s+"\0").encode("utf-16le"))
def read_int(p):
    return int.from_bytes(uc.mem_read(p,4),"little")
if "--managed" in sys.argv:
    out=ctx+0x12700
    for base,path in [("Windows",r"C:\Windows"),("System",r"C:\Windows\System32")]:
        for suffix,enc in [("W","utf-16le"),("A","ascii")]:
            fn="Get"+base+"Directory"+suffix
            data=(path+"\0").encode(enc)
            uc.mem_write(out,b"!"*64)
            assert call(fn,0,0)==len(path)+1
            assert call(fn,out,len(path))==len(path)+1 and uc.mem_read(out,64)==b"!"*64
            assert call(fn,out,len(path)+1)==len(path)
            assert uc.mem_read(out,len(data)+4)==data+b"!"*4
            assert call("GetFileAttributes"+suffix,out)==16
            assert not call(fn,0,260) and call("GetLastError")==87
    write_wide(r"C:\Windows\Fonts\absent-test.ttf")
    assert call("GetFileAttributesW",wide)==0xffffffff
    print("Virtual Windows and system paths, ANSI/UTF-16, exact and short buffers passed")
for cmd,expected in [
    ('oriwotw.exe',['oriwotw.exe']),
    ('',[r'C:\Games\oriwotw.exe']),
    (r'"C:\My Games\app.exe" -flag "two words" ""',[r'C:\My Games\app.exe','-flag','two words','']),
    (r'  exe a\"b  ',['','exe','a"b'])]:
    write_wide(cmd)
    args=call("CommandLineToArgvW",wide,ansi,dll="shell32")
    assert args and read_int(ansi)==len(expected)
    ptrs=struct.unpack(f"<{len(expected)+1}Q",uc.mem_read(args,8*(len(expected)+1)))
    assert ptrs[-1]==0
    for p,s in zip(ptrs,expected):
        raw=(s+"\0").encode("utf-16le")
        assert uc.mem_read(p,len(raw))==raw
    assert not call("LocalFree",args)
print("Command line passed: default, empty, quoted paths, escaping, LocalFree")

write_wide("C:/Games/oriwotw_Data/globalgamemanagers")
uc.mem_write(ansi,b"\xaa"*40)
assert call("GetFileAttributesExW",wide,0,ansi)==1
assert read_int(ansi+32)==(GAME/"oriwotw_Data/globalgamemanagers").stat().st_size
assert read_int(ansi+36)==0xaaaaaaaa
assert call("PathFileExistsW",wide,dll="shlwapi")==1
write_wide(r"C:\Games\oriwotw_Data\..\outside")
assert call("GetFileAttributesW",wide)==0xffffffff
assert call("CreateFileW",wide,0x80000000,1,0,(3,0))==2**64-1
write_wide(r"C:\GAMES\oriwotw_data\Boot.Config")
assert call("CreateFileW",wide,0x40000000,1,0,(3,0))==2**64-1
assert call("GetLastError")==5
f=call("CreateFileW",wide,0x80000000,1,0,(3,0))
data=(GAME/"oriwotw_Data/boot.config").read_bytes()
assert call("GetFileSize",f)==len(data)
out=ansi+512
assert call("ReadFile",f,out,12,ansi) and read_int(ansi)==12
assert uc.mem_read(out,12)==data[:12]
assert call("SetFilePointer",f,0,0,0)==0
assert call("ReadFile",f,out,4096,ansi) and read_int(ansi)==len(data)
assert uc.mem_read(out,len(data))==data
assert call("ReadFile",f,out,10,ansi) and not read_int(ansi)
assert call("SetFilePointerEx",f,2**64-4,ansi,2) and read_int(ansi)==len(data)-4
assert call("ReadFile",f,out,16,ansi) and read_int(ansi)==4
assert uc.mem_read(out,4)==data[-4:]
assert call("CloseHandle",f) and not call("ReadFile",f,out,1,ansi)
print("Read-only config passed: metadata, isolation, size, seeks, reads, EOF and close")

def register(name):
    uc.mem_write(ansi,name+b"\0")
    return call("RegisterWindowMessageA",ansi,dll="user32")
first=register(b"Window test")
assert 0xc000<=first<=0xffff and register(b"Window test")==first
assert register(b"Window")!=first and register(b"Window test")==first
assert not register(b"") and not register(b"a"*256)
print("Guest window message registration passed: range, duplicates, lengths")
desktop=call("GetThreadDesktop",call("GetCurrentThreadId"),dll="user32")
station=call("GetProcessWindowStation",dll="user32")
assert desktop and station and desktop!=station
assert not call("GetThreadDesktop",999,dll="user32")
assert not call("GetUserObjectInformationA",desktop,2,0,0,(ansi,),dll="user32")
assert read_int(ansi)==8 and call("GetLastError")==122
assert call("GetUserObjectInformationA",desktop,2,out,8,(ansi,),dll="user32")
assert uc.mem_read(out,8)==b"Default\0"
assert call("GetUserObjectInformationW",station,2,out,32,(ansi,),dll="user32")
assert uc.mem_read(out,16)=="WinSta0\0".encode("utf-16le")
uc.mem_write(ansi,b"app-lock\0")
m=call("CreateMutexA",0,1,ansi)
assert m and not call("GetLastError")
second=call("CreateMutexA",0,0,ansi)
assert second and call("GetLastError")==183
assert not call("CreateEventA",0,0,0,ansi) and call("GetLastError")==6
assert call("WaitForSingleObject",second)==0
assert call("ReleaseMutex",m) and call("ReleaseMutex",second)
assert not call("ReleaseMutex",m) and call("GetLastError")==288
assert call("CloseHandle",m) and call("CloseHandle",second)
print("Guest desktop and single-thread mutex tests passed")

write_wide(r"C:\Games\oriwotw_Data\app.info")
f=call("CreateFileW",wide,0x80000000,1,0,(3,0))
data=(GAME/"oriwotw_Data/app.info").read_bytes()
assert call("ReadFile",f,out,200,ansi) and read_int(ansi)==len(data)
assert uc.mem_read(out,len(data))==data and call("CloseHandle",f)
profile=r"C:\Users\Player\AppData\Local"
assert call("SHGetFolderPathW",0,28,0,0,(out,),dll="shell32")==0
assert uc.mem_read(out,(len(profile)+1)*2)==(profile+"\0").encode("utf-16le")
for directory in ("C:/Games/","C:/Games//oriwotw_Data/","C:/Users/Player/AppData//Local/"):
    write_wide(directory)
    assert call("GetFileAttributesW",wide)==16
    assert not call("CreateDirectoryW",wide) and call("GetLastError")==183
write_wide(profile+"//test///")
assert call("CreateDirectoryW",wide) and call("GetFileAttributesW",wide)==16
write_wide(profile+r"\test")
assert call("GetFileAttributesW",wide)==16
assert not call("CreateDirectoryW",wide) and call("GetLastError")==183
for name in [r"C:\Windows\test",profile+r"\..",profile+r"\nonexistent\child"]:
    write_wide(name)
    assert not call("CreateDirectoryW",wide)
    assert not call("DeleteFileW",wide)
write_wide(profile+r"\Moon Studios\OriAndTheWilloftheWisps\output_log.txt")
assert not call("DeleteFileW",wide) and call("GetLastError")==2
f=call("CreateFileW",wide,0x40000000,1,0,(2,0))
assert call("WriteFile",f,out,6,ansi) and read_int(ansi)==6
assert call("GetFileSize",f)==6 and call("CloseHandle",f)
assert call("DeleteFileW",wide) and not call("DeleteFileW",wide)
if "--managed" in sys.argv:
    bad=2**64-1
    folder=profile+r"\test"
    first=folder+r"\first.tmp"
    second=folder+r"\slot.dat"
    def path2(s):
        uc.mem_write(ansi,(s+"\0").encode("utf-16le"))
    write_wide(first)
    f=call("CreateFileW",wide,0xc0000000,3,0,(1,0))
    assert f!=bad
    uc.mem_write(out,b"demo")
    assert call("WriteFile",f,out,4,ansi) and call("GetFileSize",f)==4
    assert call("SetFilePointer",f,10,0,0)==10 and call("SetEndOfFile",f)
    assert call("SetFilePointer",f,0,0,0)==0 and call("ReadFile",f,out,12,ansi)
    assert read_int(ansi)==10 and uc.mem_read(out,10)==b"demo"+bytes(6)
    assert call("SetFilePointer",f,2097152,0,0)==2097152
    assert not call("WriteFile",f,out,1,ansi) and call("GetLastError")==112
    assert not call("DeleteFileW",wide) and call("GetLastError")==32
    assert call("CloseHandle",f)
    path2(second)
    assert call("CopyFileW",wide,ansi,1) and not call("CopyFileW",wide,ansi,1)
    assert not call("MoveFileExW",wide,ansi,0) and call("MoveFileExW",wide,ansi,1)
    assert call("GetFileAttributesW",wide)==0xffffffff and call("GetFileAttributesW",ansi)==32
    write_wide(folder+r"\*.DAT")
    find=call("FindFirstFileExW",wide,1,out)
    assert find!=bad and read_int(out+32)==10
    assert uc.mem_read(out+44,18)=="slot.dat\0".encode("utf-16le")
    assert not call("FindNextFileW",find,out) and call("GetLastError")==18
    assert call("FindClose",find) and not call("FindClose",find)
    write_wide(second)
    assert call("SetFileAttributesW",wide,1) and not call("DeleteFileW",wide)
    assert call("SetFileAttributesW",wide,0x80)
    f=call("CreateFileW",wide,0x80000000,1,0,(3,0))
    assert f!=bad and call("ReadFile",f,out,12,ansi) and read_int(ansi)==10
    assert uc.mem_read(out,10)==b"demo"+bytes(6)
    assert call("CloseHandle",f) and call("DeleteFileW",wide)
    for name in [r"C:\Windows\bad.tmp",folder+r"\..\bad.tmp",folder+r"\x:stream",r"C:\Games\oriwotw_Data\level0"]:
        write_wide(name)
        assert call("CreateFileW",wide,0x40000000,1,0,(2,0))==bad
    print("Private profile, seek, limit, rename, replace, enumeration and isolation passed")
call("InitializeSRWLock",out)
call("AcquireSRWLockShared",out)
call("ReleaseSRWLockShared",out)
call("AcquireSRWLockExclusive",out)
call("ReleaseSRWLockExclusive",out)
assert not read_int(out)
write_wide("session")
m=call("CreateMutexW",0,0,wide)
assert m and call("CloseHandle",m)
assert not call("OpenProcessToken",2**64-1,8,out,dll="advapi32")
assert call("GetLastError")==50
print("Guest profile, log isolation, identity metadata, locks and unsupported token passed")

import ctypes as ct
win_locale=ct.WinDLL("kernel32").GetLocaleInfoW
win_locale.argtypes=[ct.c_uint32,ct.c_uint32,ct.c_void_p,ct.c_int]
ref=(ct.c_uint16*256)()
assert call("GetUserDefaultLCID")==call("GetThreadLocale")==0x416
assert call("GetUserDefaultUILanguage")==0x0416
print("ARM64 UI language, thread and user locale all report Brazilian Portuguese")
total=0
for locale in (0x416,0x409,0x7f):
    assert call("IsValidLocale",locale,1)
    for kind in (1,2,3,6,7,14,15,20,29,31,32,39,89,0x1001,0x1004,0x20001004,0x20000005):
        n=win_locale(locale,kind|0x80000000,ref,len(ref))
        if not n: continue
        assert call("GetLocaleInfoW",locale,kind,0,0)==n
        if n>1:
            assert not call("GetLocaleInfoW",locale,kind,wide,n-1)
            assert call("GetLastError")==122
        uc.mem_write(wide,b"\xaa"*520)
        assert call("GetLocaleInfoW",locale,kind,wide,n)==n
        assert uc.mem_read(wide,n*2)==bytes(ref)[:n*2]
        assert uc.mem_read(wide+n*2,2)==b"\xaa\xaa"
        total+=1
assert total>=36 and not call("GetLocaleInfoW",0x416,0xdead,wide,128)
assert call("IsProcessorFeaturePresent",10)==1
assert call("IsProcessorFeaturePresent",13)==0
assert call("GetModuleFileNameW",0,wide,5)==5 and call("GetLastError")==122
assert uc.mem_read(wide,10)=="C:\\G\0".encode("utf-16le")
print(f"Guest locale passed: {total} comparisons with Windows, output sizes and truncation")

if "--managed" in sys.argv:
    last_idle=0
    for mask in (7,1,2,4,0,7):
        uc.mem_write(wide,b"\xdd"*32)
        assert call("GetSystemTimes",*[wide+i*8 if mask&(1<<i) else 0 for i in range(3)])==1
        idle,kernel,user,guard=struct.unpack("<4Q",uc.mem_read(wide,32))
        assert guard==0xdddddddddddddddd
        assert all(x==guard for i,x in enumerate((idle,kernel,user)) if not mask&(1<<i))
        if mask&1:
            assert idle>last_idle
            last_idle=idle
        if mask&4:assert user==350
        if mask==7:assert kernel-idle==80 and kernel+user>1000000
    print("GetSystemTimes passed idle progression, kernel including idle and optional FILETIME outputs")
process=call("GetCurrentProcess")
thread=call("GetCurrentThread")
assert call("DuplicateHandle",process,thread,process,out,(0,0,2))
h1=int.from_bytes(uc.mem_read(out,8),"little")
assert h1!=thread and call("DuplicateHandle",process,h1,process,out,(0,0,2))
h2=int.from_bytes(uc.mem_read(out,8),"little")
assert h1!=h2 and call("CloseHandle",h1) and not call("CloseHandle",h1)
assert call("GetLastError")==6
assert call("GetExitCodeThread",h2,out) and read_int(out)==259
assert call("WaitForSingleObject",h2,0)==258
assert call("GetThreadPriority",h2)==0 and call("CloseHandle",h2)
assert not call("DuplicateHandle",process,h2,process,out,(0,0,2))
assert not call("DuplicateHandle",process,thread,0,out,(0,0,2))
assert call("GetExitCodeThread",thread,out) and read_int(out)==259
print("Current thread handle tests passed: duplication, lifetime, zero timeout, foreign process rejected")

from unicorn import UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_X1,UC_ARM64_REG_X2
def page_hook(cpu,pc,size,context):
    address,n,mode=[cpu.reg_read(r) for r in (UC_ARM64_REG_X0,UC_ARM64_REG_X1,UC_ARM64_REG_X2)]
    cpu.mem_protect(address,n,{1:0,2:1,4:3}[mode])
pc=elf.get_symbol("host_pages").value
uc.hook_add(UC_HOOK_CODE,page_hook,begin=pc,end=pc)
base=call("VirtualAlloc",0,8193,0x3000,4)
assert base and base%65536==0
def query(address):
    assert call("VirtualQuery",address,ansi,48)==48
    return struct.unpack("<QQI4xQIII4x",uc.mem_read(ansi,48))
assert query(base+3)==(base,base,4,12288,4096,4,0x20000)
assert call("VirtualProtect",base+4095,2,2,out)==1 and read_int(out)==4
assert query(base+7)==(base,base,4,8192,4096,2,0x20000)
assert query(base+4096)==(base+4096,base,4,4096,4096,2,0x20000)
assert query(base+8192)==(base+8192,base,4,4096,4096,4,0x20000)
assert query(base+12288)[4:]==(0x10000,0,0)
assert not call("VirtualQuery",base,ansi,47)
assert not call("VirtualProtect",base+12287,2,2,out)
assert call("VirtualProtect",base,8192,4,out) and read_int(out)==2
assert query(base)[3]==12288
print("Guest page tests passed: alignment, size, protection split, merge, bounds")

def com(name,*args):
    return call(name,*args,dll="ole32")
assert com("CoGetContextToken",0)==0x80004003
assert com("CoGetContextToken",out)==0x800401f0
assert com("CoInitializeEx",0,2)==0
assert com("CoGetContextToken",out)==0
identity=uc.mem_read(out,8)
assert any(identity)
assert com("CoInitializeEx",0,2)==1
assert com("CoInitializeEx",0,0)==0x80010106
com("CoUninitialize")
assert com("CoGetContextToken",out)==0 and uc.mem_read(out,8)==identity
com("CoUninitialize")
assert com("CoGetContextToken",out)==0x800401f0
assert com("CoInitializeEx",0,0)==0
com("CoUninitialize")
print("Single-thread apartment tests passed: identity, nested init, mode conflict, shutdown")

from boot import METADATA,META_BASE
metadata=(GAME/METADATA).read_bytes()
n=len(metadata)
span=(n+4095)&~4095
uc.mem_map(META_BASE,span,1)
uc.mem_write(META_BASE,metadata)
write_wide("C:/Games/"+METADATA.replace("/Metadata/","\\Metadata\\"))
assert call("CreateFileW",wide,0x40000000,1,0,(3,0))==2**64-1
assert call("GetLastError")==5
f=call("CreateFileW",wide,0x80000000,1,0,(3,0))
assert f!=2**64-1 and call("GetFileSizeEx",f,out)
assert int.from_bytes(uc.mem_read(out,8),"little")==n
assert not call("GetFileInformationByHandleEx",f,1,ansi,23)
assert call("GetFileInformationByHandleEx",f,1,ansi,24)
assert struct.unpack("<QQI",uc.mem_read(ansi,20))==(span,n,1)
assert call("ReadFile",f,out,16,ansi) and uc.mem_read(out,16)==metadata[:16]
assert call("SetFilePointer",f,-4&0xffffffff,0,2)==n-4
assert call("ReadFile",f,out,16,ansi) and read_int(ansi)==4 and uc.mem_read(out,4)==metadata[-4:]
assert query(META_BASE)[4:]==(0x10000,0,0)
mapping=call("CreateFileMappingW",f,0,2,0,(0,0))
assert mapping and call("CloseHandle",f)
assert call("MapViewOfFile",mapping,4,0,0,(0,))==META_BASE
assert call("CloseHandle",mapping) and not call("CloseHandle",mapping)
assert query(META_BASE+4100)==(META_BASE+4096,META_BASE,2,span-4096,4096,2,0x40000)
assert query(META_BASE+span)[4:]==(0x10000,0,0)
assert call("UnmapViewOfFile",META_BASE)
assert not call("UnmapViewOfFile",META_BASE)
assert query(META_BASE)[4:]==(0x10000,0,0)
heap=call("GetProcessHeap")
if "--managed" in sys.argv:
    a,b=[call("HeapAlloc",heap,8,65537) for _ in range(2)]
    assert a and b and a!=b
    uc.mem_write(a+65530,b"garbage")
    assert call("HeapFree",heap,0,a) and not call("HeapFree",heap,0,a)
    assert call("HeapAlloc",heap,8,65540)==a and call("HeapSize",heap,0,a)==65540
    assert bytes(uc.mem_read(a,65540))==bytes(65540)
    assert call("HeapFree",heap,0,a) and call("HeapFree",heap,0,b)
    print("Large heap block reuse and zeroing passed")
assert query(heap-1)==(heap-4096,heap-1048576,4,4096,4096,4,0x20000)
assert query(heap)[1]==heap
assert query(heap-1048576-1)[3:]==(4096,0x10000,0,0)
assert not call("VirtualQuery",0x7fffffff0000,ansi,48)
print("Metadata tests passed: read-only access, size, EOF, mapping, close, unmap, stack bounds")

# No Internet Explorer settings are present in the offline profile.
def proxy(ptr):
    return call("WinHttpGetIEProxyConfigForCurrentUser",ptr,dll="winhttp")
uc.mem_write(wide,b"!"*48)
assert not proxy(0) and call("GetLastError")==87
assert not proxy(wide+8) and call("GetLastError")==2
assert uc.mem_read(wide,48)==b"!"*8+bytes(32)+b"!"*8
print("WinHTTP offline proxy query, bounds and error codes passed")

# Compare Win64 WSADATA result and untouched padding with Windows itself.
winsock=ct.WinDLL("ws2_32")
def wsa(index,*args):
    return call("_"+str(index),*args,dll="ws2_32")
assert wsa(116)==0xffffffff and wsa(111)==10093
assert wsa(115,2,0)==10014
assert wsa(23,23,2,17)==2**64-1 and wsa(111)==10093
opened=0
for version in (0,1,0x101,0x201,2,0x102,0x202,0x302,3):
    expected=ct.create_string_buffer(416)
    ct.memset(expected,0xee,416)
    uc.mem_write(wide,b"\xee"*416)
    status=winsock.WSAStartup(version,expected)
    try:
        assert wsa(115,version,wide)==status
        assert uc.mem_read(wide,416)==expected.raw,version
    finally:
        if not status:
            assert winsock.WSACleanup()==0
            opened+=1
for family in (2,23):
    assert wsa(23,family,2,17)==2**64-1 and wsa(111)==10050
assert call("WSASocketA",2,1,6,dll="ws2_32")==2**64-1 and wsa(111)==10050
uc.mem_write(ansi,b"host.invalid\0")
uc.mem_write(wide,b"!"*16)
assert call("getaddrinfo",ansi,0,0,wide,dll="ws2_32")==11002
assert wsa(111)==11002 and uc.mem_read(wide,16)==bytes(8)+b"!"*8
assert call("getaddrinfo",0,0,0,wide,dll="ws2_32")==11001
assert call("getaddrinfo",ansi,dll="ws2_32")==10014
for i in range(opened): assert wsa(116)==0
assert call("getaddrinfo",ansi,0,0,wide,dll="ws2_32")==10093
assert wsa(116)==0xffffffff and wsa(111)==10093
print("Win64 Winsock startup passed: 9 versions, padding, nested lifecycle and errors")

# Run two actual guest entry points from the import table without starting Unity.
import re
imports=(B.parent/"main"/"tables.c").read_text().split("const GImport gimports[] = {")[1].split("};")[0]
names=re.findall(r'"([^"]+)"',imports)
def import_address(name):
    return 0x7ff000000000+16*names.index("kernel32.dll!"+name)
parent=call("GetCurrentThreadId")
slot=call("TlsAlloc")
assert call("TlsSetValue",slot,0x3456)
ids=[]
for name in ("GetCurrentThreadId","TlsGetValue"):
    h=call("CreateThread",0,1048576,import_address(name),slot,(0x10000,out))
    tid=read_int(out)
    assert h and tid!=parent and tid not in ids
    ids.append(tid)
    assert call("GetExitCodeThread",h,out) and read_int(out)==259
    assert call("WaitForSingleObject",h,0)==258
    assert call("SetThreadPriority",h,1) and call("GetThreadPriority",h)==1
    assert call("GetThreadPriority",thread)==0
    assert call("DuplicateHandle",process,h,process,out,(0,0,2))
    dup=int.from_bytes(uc.mem_read(out,8),"little")
    assert dup!=h and call("CloseHandle",h)
    call("SetLastError",611)
    assert call("WaitForSingleObjectEx",dup,0xffffffff,0)==0
    assert call("GetLastError")==611
    assert call("GetExitCodeThread",dup,out) and read_int(out)==(tid if name=="GetCurrentThreadId" else 0)
    assert call("WaitForSingleObject",dup,0)==0 and call("CloseHandle",dup)
    assert not call("GetExitCodeThread",dup,out)
    assert call("TlsGetValue",slot)==0x3456 and call("GetCurrentThreadId")==parent
assert call("TlsFree",slot)
if "--managed" in sys.argv:
    # Run a synthetic thread in this isolated CPU. Check that the main
    # thread regains control before the polling loop can reach its return.
    from unicorn import UC_HOOK_CODE
    h=call("CreateThread",0,1048576,import_address("TlsGetValue"),0,(0x10000,out))
    assert h
    start=elf.get_symbol("I_kernel32_dll_TlsGetValue").value
    def run_test_loop(u,pc,size,data):
        u.reg_write(UC_ARM64_REG_PC,elf.get_symbol("test_clock_spin").value)
    hook=uc.hook_add(UC_HOOK_CODE,run_test_loop,begin=start,end=start)
    assert call("SwitchToThread")
    uc.hook_del(hook)
    assert call("GetExitCodeThread",h,out) and read_int(out)==259
    assert call("WaitForSingleObject",h,0xffffffff)==0
    assert call("GetExitCodeThread",h,out) and read_int(out)==73
    assert call("CloseHandle",h)
    print("ARM64 polling loop yielded to the main thread and resumed to completion")
    # A runnable caller yielding to a sleeping peer must not wait for that
    # peer's timer. The offline clock advances 1 us per read plus host_delay.
    def run_sleeper(u,pc,size,data):
        u.reg_write(UC_ARM64_REG_PC,elf.get_symbol("I_kernel32_dll_Sleep").value)
    def clock_ns():
        assert call("QueryPerformanceCounter",out)
        return word_at(out)
    delayed=[]
    for api in ("Sleep","SleepEx","SwitchToThread"):
        h=call("CreateThread",0,1048576,import_address("TlsGetValue"),100,(0x10000,out))
        assert h
        hook=uc.hook_add(UC_HOOK_CODE,run_sleeper,begin=start,end=start)
        try:
            assert call("SwitchToThread")==1
        finally:
            uc.hook_del(hook)
        assert call("WaitForSingleObject",h,0)==258
        before=clock_ns()
        result=call(api,0)
        elapsed=clock_ns()-before
        if result or elapsed>=1_000_000 or call("WaitForSingleObject",h,0)!=258:
            delayed.append((api,result,elapsed))
        before=clock_ns()
        call("Sleep",5)
        assert 5_000_000<=clock_ns()-before<6_000_000
        assert call("WaitForSingleObject",h,0xffffffff)==0
        assert call("CloseHandle",h)
    assert not delayed,delayed
    print("ARM64 zero-time yields skipped unrelated timers and positive sleeps kept their deadlines")
    for api in ("ExitThread","FreeLibraryAndExitThread"):
        ref=api=="FreeLibraryAndExitThread"
        if ref:
            assert modex(4,0x140000100) and handle()==0x140000000
        h=call("CreateThread",0,1048576,import_address("TlsGetValue"),0x140000000 if ref else 93,(0x10000,out))
        assert h
        def run_exit(u,pc,size,data):
            if ref:
                u.mem_write(u.reg_read(UC_ARM64_REG_X0)+16,struct.pack("<Q",93))
            u.reg_write(UC_ARM64_REG_PC,elf.get_symbol("I_kernel32_dll_"+api).value)
        hook=uc.hook_add(UC_HOOK_CODE,run_exit,begin=start,end=start)
        assert call("WaitForSingleObject",h,0xffffffff)==0
        uc.hook_del(hook)
        assert call("GetExitCodeThread",h,out) and read_int(out)==93
        assert call("CloseHandle",h) and call("GetCurrentThreadId")==parent
        if ref:assert not call("FreeLibrary",0x140000000)
    print("Worker exit, library release, retained exit code and main thread identity passed")
    # More completed threads than available workspace slots. A duplicated
    # handle must preserve its own exit status while unrelated slots turn over.
    keep=0
    for n in range(96):
        h=call("CreateThread",0,1048576,import_address("GetCurrentThreadId"),0,(0x10000,out))
        tid=read_int(out)
        assert h and tid!=parent and tid not in ids,(n,h,tid)
        ids.append(tid)
        assert call("GetThreadPriority",h)==0 and call("SetThreadPriority",h,2)
        assert call("WaitForSingleObject",h,0xffffffff)==0
        assert call("GetExitCodeThread",h,out) and read_int(out)==tid
        if not n:
            assert call("DuplicateHandle",process,h,process,out,(0,0,2))
            keep=int.from_bytes(uc.mem_read(out,8),"little")
            kept_tid=tid
        assert call("CloseHandle",h)
        assert call("GetExitCodeThread",keep,out) and read_int(out)==kept_tid
    assert call("CloseHandle",keep)
    print("96 sequential ARM64 workers completed with fresh IDs, priorities and a retained duplicate")
    # With every slot still owned, allocating another must report the Win32
    # resource error, not terminate the process or steal a completed worker.
    held=[]
    for n in range(41):
        h=call("CreateThread",0,1048576,import_address("GetCurrentThreadId"),0,(0x10000,out))
        if not h:break
        held.append((h,read_int(out)))
        assert call("WaitForSingleObject",h,0xffffffff)==0
    assert len(held)==40 and not h and call("GetLastError")==8
    for h,tid in held:
        assert call("GetExitCodeThread",h,out) and read_int(out)==tid
    print("All 40 outstanding thread handles preserved on capacity error")
    # Leave one slot free. Its next occupant exits while owning a live mutex.
    # Closing the thread handle alone must not let a successor inherit ownership.
    assert call("CloseHandle",held.pop(0)[0])
    mutex=call("CreateMutexW",0,0,0)
    owner=call("CreateThread",0,1048576,import_address("TlsGetValue"),mutex,(0x10000,out))
    assert mutex and owner
    def take_mutex(u,pc,size,data):
        u.reg_write(UC_ARM64_REG_PC,elf.get_symbol("I_kernel32_dll_WaitForSingleObject").value)
    hook=uc.hook_add(UC_HOOK_CODE,take_mutex,begin=start,end=start)
    assert call("WaitForSingleObject",owner,0xffffffff)==0
    uc.hook_del(hook)
    assert call("GetExitCodeThread",owner,out) and read_int(out)==0
    assert call("CloseHandle",owner) and call("WaitForSingleObject",mutex,0)==258
    assert not call("CreateThread",0,1048576,import_address("GetCurrentThreadId"),0,(0x10000,out))
    assert call("GetLastError")==8 and call("CloseHandle",mutex)
    h=call("CreateThread",0,1048576,import_address("GetCurrentThreadId"),0,(0x10000,out))
    assert h and call("WaitForSingleObject",h,0xffffffff)==0 and call("CloseHandle",h)
    for h,tid in held:
        assert call("CloseHandle",h)
    print("Exited mutex owner slot stayed reserved until the last mutex handle closed")
print("Worker tests passed: two ARM64 entries, switching, joins, exit status, private TLS and handle lifetime")

# No writes to either the PC or Android environment.
empty=call("GetEnvironmentStringsW")
assert uc.mem_read(empty,4)==bytes(4)
write_wide("Ori_test")
value="S\u00e3o Paulo"
uc.mem_write(out,(value+"\0").encode("utf-16le"))
assert call("SetEnvironmentVariableW",wide,out)
block=call("GetEnvironmentStringsW")
expected=("Ori_test="+value+"\0\0").encode("utf-16le")
assert bytes(uc.mem_read(block,len(expected)))==expected and uc.mem_read(empty,4)==bytes(4)
write_wide("ORI_TEST")
assert call("GetEnvironmentVariableW",wide,0,0)==len(value)+1
assert call("GetEnvironmentVariableW",wide,ansi,len(value))==len(value)+1
assert call("GetEnvironmentVariableW",wide,ansi,40)==len(value)
assert uc.mem_read(ansi,2*len(value))==value.encode("utf-16le")
assert call("SetEnvironmentVariableW",wide,0)
assert not call("GetEnvironmentVariableW",wide,ansi,40) and call("GetLastError")==203
assert bytes(uc.mem_read(block,len(expected)))==expected
assert call("FreeEnvironmentStringsW",empty) and call("FreeEnvironmentStringsW",block)
assert not call("FreeEnvironmentStringsW",block)
write_wide("a=b")
assert not call("SetEnvironmentVariableW",wide,out)
print("Environment tests passed: private snapshot, case, Unicode value, bounds and deletion")
call("InitializeCriticalSection",out)
assert call("TryEnterCriticalSection",out)
call("EnterCriticalSection",out)
assert read_int(out+12)==2
call("LeaveCriticalSection",out)
call("LeaveCriticalSection",out)
assert read_int(out+12)==0
call("DeleteCriticalSection",out)
print("Critical section ownership and recursion passed")
if "--managed" in sys.argv:
    section=ctx+0x8400
    cv=section+48
    call("InitializeCriticalSection",section)
    call("InitializeConditionVariable",cv)
    assert not call("SleepConditionVariableCS",cv,section,0) and call("GetLastError")==87
    call("EnterCriticalSection",section)
    for timeout in (0,2):
        call("WakeAllConditionVariable",cv)
        assert not call("SleepConditionVariableCS",cv,section,timeout)
        assert call("GetLastError")==1460 and read_int(section+12)==1
        assert word_at(section+16)==call("GetCurrentThreadId")
    for all_waiters in (0,1):
        uc.mem_write(section+56,struct.pack("<I",all_waiters))
        h=call("CreateThread",0,1048576,import_address("TlsGetValue"),section,(0x10000,out))
        assert h
        def signal(u,pc,size,data):
            u.reg_write(UC_ARM64_REG_PC,elf.get_symbol("test_condition_wake").value)
        hook=uc.hook_add(UC_HOOK_CODE,signal,begin=start,end=start)
        assert call("SleepConditionVariableCS",cv,section,0xffffffff if not all_waiters else 1000)==1
        uc.hook_del(hook)
        assert read_int(section+12)==1 and word_at(section+16)==call("GetCurrentThreadId")
        assert call("GetExitCodeThread",h,out) and read_int(out)==42
        assert call("CloseHandle",h) and word_at(cv)==0
    call("LeaveCriticalSection",section)
    call("DeleteCriticalSection",section)
    print("ARM64 condition timeouts, single and all wakes, contended reacquisition and ownership passed")

uc.mem_write(out,b"\xff"*72)
assert not call("GlobalMemoryStatusEx",out) and call("GetLastError")==87
uc.mem_write(out,struct.pack("<I",64))
assert call("GlobalMemoryStatusEx",out)==1
length,percent,total,free,limit,available,space,left,reserved=struct.unpack("<II7Q",uc.mem_read(out,64))
assert length==64 and 0<=percent<=100 and 0<free<=640*1024*1024<total
assert limit==total and available==free and space>=left>total and not reserved
assert uc.mem_read(out+64,8)==b"\xff"*8
print("Win64 process memory limits, structure size and bounds passed")

def user(name,*args):
    return call(name,*args,dll="user32")
assert [user("GetSystemMetrics",n) for n in (0,1,76,77,78,79,80)]==[1280,720,0,0,1280,720,1]
if "--managed" in sys.argv:
    def gdi(name,*args):
        return call(name,*args,dll="gdi32")
    hdr,pp,meta,info=ctx+0x12000,ctx+0x12100,ctx+0x12200,ctx+0x12300
    dc=user("GetDC")
    assert dc==0x4900
    for height in (19,-19):
        uc.mem_write(hdr,struct.pack("<IiiHHI20x4I68x",124,19,height,1,32,3,0xff0000,0xff00,0xff,0xff000000))
        uc.mem_write(pp,b"!"*16)
        assert not gdi("CreateDIBSection",dc,hdr,0,pp,(1,0))
        assert call("GetLastError")==87 and uc.mem_read(pp,16)==bytes(8)+b"!"*8
        dib=gdi("CreateDIBSection",dc,hdr,0,pp,(0,0))
        bits=int.from_bytes(uc.mem_read(pp,8),"little")
        assert dib and bits and uc.mem_read(bits,19*19*4)==bytes(19*19*4)
        uc.mem_write(bits,b"BGRA")
        uc.mem_write(meta,b"!"*108)
        assert gdi("GetObjectA",dib,104,meta)==104
        assert struct.unpack("<IIIIHH4xQ",uc.mem_read(meta,32))==(0,19,19,76,1,32,bits)
        assert struct.unpack("<i",uc.mem_read(meta+40,4))[0]==height
        assert uc.mem_read(meta+72,12)==uc.mem_read(hdr+40,12) and uc.mem_read(meta+104,4)==b"!"*4
        mask=gdi("CreateBitmap",19,19,1,1,(0,))
        assert mask and mask!=dib and gdi("GetObjectA",mask,32,meta)==32 and read_int(meta+12)==4
        uc.mem_write(info,struct.pack("<III4xQQ",0,7,8,mask,dib))
        h=user("CreateIconIndirect",info)
        assert h and h not in (mask,dib)
        assert gdi("DeleteObject",mask) and gdi("DeleteObject",dib)
        assert not gdi("DeleteObject",dib) and not user("CreateIconIndirect",info)
        assert not user("DestroyIcon",h) and not gdi("DeleteObject",h)
        assert user("SetCursor",h)==0 and user("SetCursor",h)==h
        assert user("DestroyCursor",h) and not user("DestroyCursor",h)
        assert not user("SetCursor",0)
    assert user("ReleaseDC",0,dc)
    uc.mem_write(hdr+8,struct.pack("<I",0x80000000))
    assert not gdi("CreateDIBSection",0,hdr,0,pp,(0,0)) and not any(uc.mem_read(pp,8))
    assert not gdi("CreateBitmap",0xffffffff,16,1,1,(0,))
    print("Win64 V5 DIB, signed height, bitmap mask stride, cursor lifetime and invalid handles passed")
    # Call the translated Unity cursor routine with synthetic pixels and a hotspot.
    # Keep the CRT's optional SIMD feature bit clear in this isolated fixture.
    uc.mem_map(0x161708000,4096)
    rgba=ctx+0x12500
    uc.mem_write(rgba,bytes(range(64)))
    uc.mem_write(info,struct.pack("<ff",1,2))
    uc.mem_write(ctx,struct.pack("<10Q",0,rgba,4,0,ctx+0x9008,0,0,0,4,info))
    uc.reg_write(UC_ARM64_REG_SP,0xfffffe0)
    uc.reg_write(UC_ARM64_REG_LR,stop)
    uc.reg_write(UC_ARM64_REG_X0,ctx)
    uc.emu_start(elf.get_symbol("F_1605d1020").value,stop,count=50000)
    uc.mem_unmap(0x161708000,4096)
    assert uc.reg_read(UC_ARM64_REG_PC)==stop
    handle=word_at(ctx)
    assert handle
    slots=elf.get_symbol("gdi_slots")
    rec=slots.value+(handle%128)*(slots.size//128)
    assert word_at(rec)==handle and read_int(rec+16)==3
    assert (read_int(rec+40),read_int(rec+44))==(1,2)
    actual=bytes(uc.mem_read(word_at(rec+8),64))
    expected=bytes((j&~3)+(2,1,0,3)[j&3] for j in range(64))
    assert actual==expected
    assert user("DestroyCursor",handle)
    print("Translated Unity cursor converted all synthetic pixels to BGRA and retained its hotspot after bitmap release")
monitor=user("MonitorFromPoint",719<<32|1279,0)
assert monitor and not user("MonitorFromPoint",720<<32|1280,0)
assert user("MonitorFromPoint",0xffffffff,2)==monitor
for suffix,stride in (("A",1),("W",2)):
    size=40+32*stride
    uc.mem_write(out,struct.pack("<I",size)+b"\xff"*size)
    assert user("GetMonitorInfo"+suffix,monitor,out)
    assert struct.unpack("<8iI",uc.mem_read(out+4,36))==(0,0,1280,720,0,0,1280,720,1)
    assert uc.mem_read(out+size,4)==b"\xff"*4
    size=8+416*stride
    uc.mem_write(out,struct.pack("<I",size)+b"\xff"*size)
    assert user("EnumDisplayDevices"+suffix,0,0,out,0)
    assert not user("EnumDisplayDevices"+suffix,0,1,out,0)
    assert read_int(out+4+160*stride)==5
    assert uc.mem_read(out+size,4)==b"\xff"*4
    size=92+64*stride
    uc.mem_write(ansi,b"\xff"*(size+4))
    uc.mem_write(ansi+32*stride+4,struct.pack("<H",size))
    assert user("EnumDisplaySettings"+suffix,out+4,0xffffffff,ansi)
    assert struct.unpack("<IIIII",uc.mem_read(ansi+40+64*stride,20))==(32,1280,720,0,60)
    assert uc.mem_read(ansi+size,4)==b"\xff"*4
    assert not user("EnumDisplaySettings"+suffix,out+4,1,ansi)
print("Display tests passed: bounds, logical desktop, monitor, adapter and ANSI / Unicode modes")

if elf.get_symbol("settings_input") is not None:
    from unity_boot import SETTINGS,SETTINGS_SHA
    import hashlib
    cfg=(GAME/SETTINGS).read_bytes()
    assert hashlib.sha256(cfg).hexdigest()==SETTINGS_SHA
    base=0x190000000
    uc.mem_map(base,(len(cfg)+4095)&~4095,1)
    uc.mem_write(base,cfg)
    uc.mem_write(elf.get_symbol("settings_input").value,struct.pack("<Q",base))
    write_wide("C:/Games/"+SETTINGS)
    assert call("CreateFileW",wide,0x40000000,1,0,(3,0))==2**64-1
    h=call("CreateFileW",wide,0x80000000,1,0,(3,0))
    assert call("GetFileSize",h)==len(cfg)
    assert call("ReadFile",h,out,64,ansi) and uc.mem_read(out,64)==cfg[:64]
    assert call("SetFilePointer",h,0xfffffff0,0,2)==len(cfg)-16
    assert call("ReadFile",h,out,64,ansi) and read_int(ansi)==16 and uc.mem_read(out,16)==cfg[-16:]
    assert not call("WriteFile",h,out,1,ansi)
    assert call("CloseHandle",h)
    print("Settings read-only, seek and EOF checks passed")
    if elf.get_symbol("engine_inputs") is not None:
        from guest_inputs import FILES
        for index,(rel,digest) in enumerate(FILES.values()):
            image=(GAME/rel).read_bytes()
            assert hashlib.sha256(image).hexdigest()==digest
            address=0x1a0000000+0x1000000*index
            uc.mem_map(address,(len(image)+4095)&~4095,1)
            uc.mem_write(address,image)
            dest=elf.get_symbol("engine_inputs").value+8*index
            uc.mem_write(dest,struct.pack("<Q",address))
            for filename in (rel,"C:/Games/"+rel.upper()):
                write_wide(filename)
                assert call("CreateFileW",wide,0x40000000,1,0,(3,0))==2**64-1
                h=call("CreateFileW",wide,0x80000000,1,0,(3,0))
                assert call("GetFileSize",h)==len(image),filename
                assert call("ReadFile",h,out,32,ansi) and uc.mem_read(out,32)==image[:32]
                assert call("SetFilePointer",h,0xfffffff8,0,2)==len(image)-8
                assert call("ReadFile",h,out,32,ansi) and read_int(ansi)==8
                assert uc.mem_read(out,8)==image[-8:]
                assert not call("WriteFile",h,out,8,ansi)
                assert call("CloseHandle",h)
            assert read_int(elf.get_symbol("engine_read").value+4*index)==80
            uc.mem_write(dest,bytes(8))
        print("Read-only Unity libraries: absolute and relative paths, lengths, EOF and counters passed")
    desk=user("GetDesktopWindow")
    assert desk and user("IsWindow",desk) and not user("IsWindow",desk+1)
    assert user("GetClientRect",desk,out) and struct.unpack("<4i",uc.mem_read(out,16))==(0,0,1280,720)
    for ex in [False,True]:
        write_wide("NativeTest")
        wc=bytearray(80)
        struct.pack_into("<I",wc,0,80 if ex else 0)
        struct.pack_into("<Q",wc,8,0x160001000)
        struct.pack_into("<Q",wc,64,wide)
        uc.mem_write(out,bytes(wc))
        name="RegisterClassExW" if ex else "RegisterClassW"
        atom=user(name,out)
        assert atom and not user(name,out)
        assert user("UnregisterClassW",atom if ex else wide,0)
        assert not user("UnregisterClassW",wide,0)
    print("Virtual desktop and class registration passed")

if elf.get_symbol("pipe_table") is not None:
    for index in (10,11,12):
        handle=call("GetStdHandle",(-index)&0xffffffff)
        assert handle and call("GetFileType",handle)==3
        assert call("DuplicateHandle",2**64-1,handle,2**64-1,out,(0,1,2))
        dup=int.from_bytes(uc.mem_read(out,8),"little")
        assert dup!=handle and call("GetFileType",dup)==3
        if index==10:
            assert call("ReadFile",dup,ansi,10,out) and not read_int(out)
        else:
            uc.mem_write(ansi,b"test")
            assert call("WriteFile",dup,ansi,4,out) and read_int(out)==4
        assert call("CloseHandle",dup) and not call("CloseHandle",dup)
        assert call("GetFileType",handle)==3
    assert not call("CloseHandle",2**64-2)
    print("Guest standard pipe duplication, I/O and lifetime checks passed")

if elf.get_symbol("file_index") is not None:
    write_wide("C:/Games/oriwotw_Data/boot.config")
    f=call("CreateFileW",wide,0x80000000,1,0,(3,0))
    assert f!=2**64-1 and call("DuplicateHandle",process,f,process,out,(0,1,2))
    alias=int.from_bytes(uc.mem_read(out,8),"little")
    assert alias!=f and call("ReadFile",alias,out,4,ansi)
    assert call("SetFilePointer",f,0,0,1)==4
    assert call("CloseHandle",f) and not call("ReadFile",f,out,4,ansi)
    assert call("ReadFile",alias,out,10,ansi) and read_int(ansi)==10
    assert call("CloseHandle",alias) and not call("CloseHandle",alias)
    print("Duplicated file position and lifetime passed")

if elf.get_symbol("file_index") is not None:
    write_wide(profile+r"\Moon Studios\OriAndTheWilloftheWisps\output_log.txt")
    a=call("CreateFileW",wide,0x40000000,3,0,(2,0))
    b=call("CreateFileW",wide,0x40000000,3,0,(4,0))
    assert a!=b and a!=2**64-1 and b!=2**64-1
    assert call("CreateFileW",wide,0x40000000,1,0,(4,0))==2**64-1
    assert call("GetLastError")==32
    assert call("WriteFile",a,out,4,ansi) and call("GetFileSize",b)==4
    assert call("SetFilePointer",b,0,0,1)==0
    assert call("SetFilePointer",b,0,0,2)==4 and call("WriteFile",b,out,3,ansi)
    assert call("GetFileSize",a)==7
    assert call("CloseHandle",a) and not call("DeleteFileW",wide)
    assert call("CloseHandle",b) and call("DeleteFileW",wide)
    print("Unity stdout and stderr sharing, independent offsets, deny-write and deletion passed")

if elf.get_symbol("I_kernel32_dll_InterlockedPopEntrySList"):
    head=ctx+0x5000
    call("InitializeSListHead",head)
    assert call("InterlockedPopEntrySList",head)==0
    assert call("InterlockedPushEntrySList",head,head+16)==0
    assert call("InterlockedPushEntrySList",head,head+32)==head+16
    assert call("QueryDepthSList",head)==2
    assert call("InterlockedPopEntrySList",head)==head+32
    assert call("InterlockedFlushSList",head)==head+16
    assert call("QueryDepthSList",head)==0
    print("Win64 stack push, pop, flush, depth and alignment passed")
if elf.get_symbol("I_advapi32_dll_RegSetValueExA"):
    write_wide("Software\\VirtualDesktopTest")
    assert not call("RegCreateKeyW",0x80000001,wide,out,dll="advapi32")
    k=int.from_bytes(uc.mem_read(out,8),"little")
    uc.mem_write(ansi,b"Example\0")
    uc.mem_write(out,b"\x34\x12\x00\x00")
    assert not call("RegSetValueExA",k,ansi,0,4,(out,4),dll="advapi32")
    write_wide("EXAMPLE")
    uc.mem_write(out+16,bytes(4))
    assert call("RegQueryValueExW",k,wide,0,out+32,(out+64,out+16),dll="advapi32")==234
    assert read_int(out+16)==4 and read_int(out+32)==4
    assert not call("RegQueryValueExW",k,wide,0,out+32,(out+64,out+16),dll="advapi32")
    assert read_int(out+64)==0x1234
    assert not call("RegCloseKey",k,dll="advapi32")
    assert call("RegQueryValueExW",k,wide,0,out+32,(out+64,out+16),dll="advapi32")==6
    assert user("GetRawInputDeviceList",0,out,16)==0 and read_int(out)==0
    assert user("SetCursorPos",65,123) and user("GetCursorPos",out)
    assert (read_int(out),read_int(out+4))==(65,123)
    assert call("timeBeginPeriod",1,dll="winmm")==0
    assert call("timeEndPeriod",1,dll="winmm")==0
    assert call("timeEndPeriod",1,dll="winmm")==97
    print("Virtual desktop preferences, cursor, raw input and timing checks passed")

if "--managed" in sys.argv:
    from unicorn.arm64_const import UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3
    def send_pointer(x,y,action):
        for reg,val in zip((UC_ARM64_REG_X0,UC_ARM64_REG_X1,UC_ARM64_REG_X2,UC_ARM64_REG_X3),
                           (x,y,action,7145)):uc.reg_write(reg,val)
        uc.reg_write(UC_ARM64_REG_LR,stop)
        uc.reg_write(UC_ARM64_REG_SP,0xfffffe0)
        uc.emu_start(elf.get_symbol("push_pointer").value,stop,count=5000)
        assert uc.reg_read(UC_ARM64_REG_PC)==stop
    wnd=elf.get_symbol("guest_window").value
    uc.mem_write(wnd,struct.pack("<Q",0x4200))
    send_pointer(321,451,0)
    assert not user("PeekMessageW",out,0,0x100,0x109,(1,))
    assert user("PeekMessageW",out,0,0,0,(0,)) and read_int(out+8)==0x201
    assert not user("GetKeyState",1)
    assert user("PeekMessageW",out,0,0,0,(1,)) and read_int(out+8)==0x201
    assert read_int(out+24)==(451<<16|321) and read_int(out+32)==7145
    assert user("GetKeyState",1)==0x8000 and user("GetAsyncKeyState",1)==0x8001
    assert user("GetAsyncKeyState",1)==0x8000
    track=ctx+0x8400
    def track_touch(flags,hwnd=0x4200,cb=24):
        uc.mem_write(track,struct.pack("<IIQII",cb,flags,hwnd,0xffffffff,0x11223344))
        return user("TrackMouseEvent",track)
    assert not user("TrackMouseEvent",0) and not track_touch(2,cb=20)
    assert not track_touch(2,hwnd=0x9999)
    assert track_touch(3) and track_touch(0x40000000,hwnd=0)
    assert struct.unpack("<IIQII",uc.mem_read(track,24))==(24,3,0x4200,400,0x11223344)
    assert not user("PeekMessageW",out,0,0,0,(1,))
    uc.reg_write(UC_ARM64_REG_X0,402000000)
    uc.reg_write(UC_ARM64_REG_LR,stop)
    uc.reg_write(UC_ARM64_REG_SP,0xfffffe0)
    uc.emu_start(elf.get_symbol("host_delay").value,stop,count=5000)
    assert uc.reg_read(UC_ARM64_REG_PC)==stop
    assert user("PeekMessageW",out,0,0,0,(1,)) and read_int(out+8)==0x2a1
    assert read_int(out+24)==(451<<16|321)
    assert not user("PeekMessageW",out,0,0,0,(1,))
    assert track_touch(1) and track_touch(0x80000001) and track_touch(0x40000000)
    assert read_int(track+4)==2
    for x in range(90):send_pointer(x,3,1)
    send_pointer(2000,1000,2)
    for i in range(63):assert user("PeekMessageW",out,0,0,0,(1,)) and read_int(out+8)==0x200
    assert user("PeekMessageW",out,0,0,0,(1,)) and read_int(out+8)==0x202
    assert read_int(out+24)==(719<<16|1279) and not user("GetKeyState",1)
    assert not user("PeekMessageW",out,0,0x200,0x20f,(1,))
    assert user("PeekMessageW",out,0,0,0,(0,)) and read_int(out+8)==0x2a3
    assert user("PeekMessageW",out,0,0,0,(1,)) and read_int(out+8)==0x2a3
    assert track_touch(0x40000000) and not read_int(track+4)
    print("Touch tracking, default timeout, cancellation, message filtering and single leave passed")
    assert not user("PeekMessageW",out,0,0,0,(1,))
    def key(vk,down,ms=8123):
        for reg,val in zip((UC_ARM64_REG_X0,UC_ARM64_REG_X1,UC_ARM64_REG_X2),(vk,down,ms)):
            uc.reg_write(reg,val)
        uc.reg_write(UC_ARM64_REG_LR,stop)
        uc.reg_write(UC_ARM64_REG_SP,0xfffffe0)
        uc.emu_start(elf.get_symbol("push_key").value,stop,count=5000)
        assert uc.reg_read(UC_ARM64_REG_PC)==stop
    def check_key(vk,bits,msg=0x100,remove=1):
        assert user("PeekMessageW",out,0,0,0,(remove,))
        assert read_int(out+8)==msg and read_int(out+16)==vk
        assert read_int(out+24)==bits and read_int(out+32)==8123
    key(256,1)
    key(1,1)
    key(32,2)
    key(39,1)
    key(39,1)
    key(32,1)
    assert user("MsgWaitForMultipleObjects",0,0,0,0,(1,))==0
    assert user("MsgWaitForMultipleObjects",0,0,0,0,(6,))==258
    assert not user("PeekMessageW",out,0,0x200,0x20f,(1,))
    check_key(39,0x14d0001,remove=0)
    assert not user("GetKeyState",39)
    check_key(39,0x14d0001)
    check_key(32,0x390001)
    assert user("GetMessageTime")==8123
    assert user("GetKeyNameTextW",0x14d0001,out,12)==5
    assert uc.mem_read(out,12)=="Right\0".encode("utf-16le")
    assert user("GetKeyState",39)==user("GetKeyState",32)==0x8000
    assert user("GetAsyncKeyState",39)==0x8001
    assert user("GetAsyncKeyState",39)==0x8000
    key(32,0)
    key(39,0)
    check_key(32,0xc0390001,0x101)
    check_key(39,0xc14d0001,0x101)
    assert not user("GetKeyState",32) and not user("GetKeyState",39)
    assert user("GetAsyncKeyState",32)==1
    key(13,1)
    send_pointer(31,79,0)
    send_pointer(31,79,2)
    assert user("PeekMessageW",out,0,0,0,(1,)) and read_int(out+8)==0x201
    assert user("PeekMessageW",out,0,0x100,0x109,(1,)) and read_int(out+16)==13
    assert user("PeekMessageW",out,0,0,0,(1,)) and read_int(out+8)==0x202
    for i in range(110):
        key(65,1)
        key(65,0)
    key(13,0)
    for i in range(63):
        check_key(65,0x1e0001)
        check_key(65,0xc01e0001,0x101)
    check_key(13,0xc01c0001,0x101)
    assert not user("GetKeyState",13) and not user("PeekMessageW",out,0,0,0,(1,))
    print("ARM64 simultaneous keys, pointer mixing, filtering, scan codes and release under load passed")
    uc.mem_write(wnd,bytes(8))
    print("Touch down, motion, release, coordinate bounds, queue pressure and event filtering passed")

if elf.get_symbol("scene_inputs"):
    slots=["level0","sharedassets0.assets","globalgamemanagers.assets.resS","sharedassets0.assets.resS"]
    if "--managed" in sys.argv:
        from managed_inputs import OPTIONAL
        slots=OPTIONAL
    for i,file in enumerate(slots):
        if file=="shared307.bin":
            from scene_bundle import manifest
            desc=manifest()
            pack=0x200000000
            length=desc[-1][1]+desc[-1][2]
            uc.mem_map(pack,(length+4095)&~4095)
            ptr=elf.get_symbol("scene_inputs").value+i*8
            size=elf.get_symbol("scene_sizes").value+i*4
            write_wide("C:/Games/oriwotw_Data/"+desc[0][0])
            assert call("CreateFileW",wide,0x80000000,1,0,(3,0))==2**64-1
            uc.mem_write(ptr,struct.pack("<Q",pack))
            uc.mem_write(size,struct.pack("<I",length-1))
            write_wide("C:/Games/oriwotw_Data/"+desc[-1][0])
            assert call("CreateFileW",wide,0x80000000,1,0,(3,0))==2**64-1
            uc.mem_write(size,struct.pack("<I",length))
            handles=[]
            for k,(name,off,n,sha) in enumerate(desc):
                write_wide(("C:/Games/" if k%2 else "")+"oriwotw_Data/"+name.upper())
                marker=struct.pack("<I",k+1)
                uc.mem_write(pack+off+n-4,marker)
                h=call("CreateFileW",wide,0x80000000,1,0,(3,0))
                assert call("GetFileSize",h)==n,name
                assert call("SetFilePointer",h,n-4,0,0)==n-4
                assert call("ReadFile",h,out,8,ansi) and read_int(ansi)==4
                assert uc.mem_read(out,4)==marker
                handles.append(h)
            assert len(set(handles))==len(desc)
            tiles=list(dict.fromkeys((off+n-1)//(4<<20) for _,off,n,_ in desc))
            observed=read_int(elf.get_symbol("hint_count").value)
            print("Packed scene page hints:",observed,"expected",len(tiles)-16,"for",len(tiles),"distinct tiles")
            assert observed==len(tiles)-16 and read_int(elf.get_symbol("invalid_hint").value)==0
            assert list(struct.unpack("<%dI"%observed,uc.mem_read(elf.get_symbol("evicted").value,4*observed)))==tiles[:-16]
            # An old span must still be readable. Its re-entry evicts the next tile.
            first=handles[0]
            assert call("SetFilePointer",first,desc[0][2]-4,0,0)==desc[0][2]-4
            assert call("ReadFile",first,out,4,ansi) and read_int(ansi)==4 and read_int(out)==1
            assert read_int(elf.get_symbol("hint_count").value)==observed+1
            assert read_int(elf.get_symbol("evicted").value+4*observed)==tiles[-16]
            for h in reversed(handles):assert call("CloseHandle",h)
            for bad in ["sharedassets02.assets","sharedassets2.assets.bak","shared307.bin","../sharedassets2.assets"]:
                write_wide("C:/Games/oriwotw_Data/"+bad)
                assert call("CreateFileW",wide,0x80000000,1,0,(3,0))==2**64-1
            write_wide("C:/Games/oriwotw_Data/sharedassets*.assets")
            search=call("FindFirstFileW",wide,out)
            assert search!=2**64-1
            listed={}
            while True:
                item=bytes(uc.mem_read(out+44,520)).decode("utf-16le").split("\0")[0]
                assert item not in listed
                listed[item]=read_int(out+32)
                if not call("FindNextFileW",search,out):break
            assert call("GetLastError")==18 and call("FindClose",search)
            assert all(listed.get(n)==length for n,offset,length,sha in desc)
            assert "sharedassets1.assets" not in listed and "shared307.bin" not in listed
            print("Verified all 253 packed file extents, enumeration, truncated pack, EOF, aliases and traversal")
            continue
        marker=("test-%d"%i).encode()
        ptr=ctx+0x6000+i*16
        uc.mem_write(ptr,marker)
        write_wide("C:/Games/oriwotw_Data/"+file)
        assert call("CreateFileW",wide,0x80000000,1,0,(3,0))==2**64-1
        uc.mem_write(elf.get_symbol("scene_inputs").value+i*8,struct.pack("<Q",ptr))
        uc.mem_write(elf.get_symbol("scene_sizes").value+i*4,struct.pack("<I",len(marker)))
        assert call("CreateFileW",wide,0x40000000,1,0,(3,0))==2**64-1
        h=call("CreateFileW",wide,0x80000000,1,0,(3,0))
        assert call("GetFileSize",h)==len(marker)
        assert call("ReadFile",h,out,64,ansi) and read_int(ansi)==len(marker)
        assert uc.mem_read(out,len(marker))==marker
        assert call("CloseHandle",h)
        if i==len(slots)-1:
            write_wide("OriWotW_Data/"+file.upper())
            alias=call("CreateFileW",wide,0x80000000,1,0,(3,0))
            assert alias!=2**64-1 and call("GetFileSize",alias)==len(marker)
            assert call("CloseHandle",alias)
            for bad in ("C:/Games/oriwotw_Data/sub/"+file, "oriwotw_Data/../"+file,
                        "oriwotw_Data/"+file+"x"*64, "oriwotw_Data/"+chr(ord(file[0])+256)+file[1:]):
                write_wide(bad)
                assert call("CreateFileW",wide,0x80000000,1,0,(3,0))==2**64-1
        if file=="sharedassets2.resource" and "--effects" in sys.argv:
            import effect_inputs as fx,hashlib
            original,sha=fx.registered()[file]
            raw=original.read_bytes()
            assert hashlib.sha256(raw).hexdigest()==sha
            data,dest=ctx+0x100000,ctx+0x120000
            uc.mem_write(data,raw)
            uc.mem_write(elf.get_symbol("scene_inputs").value+i*8,struct.pack("<Q",data))
            uc.mem_write(elf.get_symbol("scene_sizes").value+i*4,struct.pack("<I",len(raw)))
            write_wide("oriwotw_Data/"+file)
            h=call("CreateFileW",wide,0x80000000,1,0,(3,0))
            assert call("GetFileSize",h)==len(raw)
            for d in reversed(fx.inspect()):
                offset,length=d["offset"],d["size"]
                assert call("SetFilePointer",h,offset,0,0)==offset
                assert call("ReadFile",h,dest,length,ansi) and read_int(ansi)==length
                assert uc.mem_read(dest,length)==raw[offset:offset+length]
            assert call("CloseHandle",h)
            print("ARM64 read all seven supplied FSB5 sections byte-for-byte in reverse order")
    for j in range(0,len(slots),63):
        word=elf.get_symbol("scene_queries").value+(j//63)*8
        assert int.from_bytes(uc.mem_read(word,8),"little")== (1<<min(63,len(slots)-j))-1
    print("Read-only external scene slots: absent, selected, bounds, and deny-write passed")
    if "--managed" in sys.argv:
        # Switch only after the entire reference desktop suite has passed.
        uc.reg_write(UC_ARM64_REG_SP,0xfffffe0)
        uc.reg_write(UC_ARM64_REG_LR,stop)
        uc.emu_start(elf.get_symbol("ori_full_hd").value,stop,count=500)
        assert uc.reg_read(UC_ARM64_REG_PC)==stop
        assert [user("GetSystemMetrics",n) for n in (0,1,78,79)]==[1920,1080,1920,1080]
        assert user("MonitorFromPoint",(1079<<32)|1919,0)==0x4100
        assert not user("MonitorFromPoint",(1080<<32)|1920,0)
        assert user("GetCursorPos",out)==1 and struct.unpack("<ii",uc.mem_read(out,8))==(960,540)
        assert user("SetCursorPos",2048,1536)==1
        assert user("GetCursorPos",out)==1 and struct.unpack("<ii",uc.mem_read(out,8))==(1919,1079)
        print("ARM64 1920x1080 guest metrics, monitor and cursor bounds passed")
