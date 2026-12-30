"""Run the ARM64 file/registry API and Android storage in fresh virtual CPUs.
Only POSIX calls are substituted. Test files live under a new PC temporary directory.
"""
import gc,os,struct,subprocess,tempfile,sys
from pathlib import Path
import lief
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM,UC_HOOK_CODE
from unicorn.arm64_const import *
from boot import OUT,SRC,FLAGS,NATIVE_BASE
FIXTURE=r"""
#include <sys/stat.h>
#include <stdlib.h>
#include <errno.h>
#include <unistd.h>
#include <sys/file.h>
#include <fcntl.h>
#include <stdio.h>
#define STUB __attribute__((noinline)) 
STUB int open(const char *p,int f,...){__builtin_trap();}
STUB int openat(int d,const char *p,int f,...){__builtin_trap();}
STUB int close(int f){__builtin_trap();}
STUB int fsync(int f){__builtin_trap();}
STUB int unlinkat(int d,const char *p,int flags){__builtin_trap();}
STUB int renameat(int d,const char *p,int to,const char *name){__builtin_trap();}
STUB ssize_t write(int fd,const void *p,size_t n){__builtin_trap();}
STUB ssize_t read(int fd,void *p,size_t n){__builtin_trap();}
STUB void *malloc(size_t n){__builtin_trap();}
STUB long length_of(int f){__asm__ volatile("" : "+r"(f));return f;}
void free(void *p){}
int flock(int fd,int operation){return 0;}
uid_t geteuid(void){return 12345;}
int fstat(int f,struct stat *s){
    s->st_uid=12345;s->st_mode=f==3?S_IFDIR|0700:S_IFREG|0600;
    s->st_size=length_of(f);return 0;
}
int *__errno(void){static int err;return &err;}
"""
apis="CreateDirectoryW RemoveDirectoryW GetFileAttributesW GetLongPathNameW CreateFileW WriteFile ReadFile SetFilePointer SetEndOfFile FlushFileBuffers CloseHandle MoveFileExW DeleteFileW SetFileAttributesW CopyFileW GetLastError".split()
reg="RegCreateKeyW RegOpenKeyExW RegSetValueExA RegQueryValueExA RegCloseKey".split()
symbols=["I_kernel32_dll_"+n for n in apis]+["I_advapi32_dll_"+n for n in reg]
base=0x8000000
ctx,wide,buf,wide2,rsp,stop,scratch=base,base+4096,base+8192,base+16384,base+32768,base+0xf0000,base+0x100000
guest=r"C:\Users\Player\AppData\Local\VirtualGame"
def build(where):
    subprocess.run([*FLAGS,"-DPOCO_SCENE","-DAK_OFFLINE","-DLOAD_UNITY","-I",OUT/"dx-android/gen","-I",OUT/"coverage/unity","-c",SRC/"boot.c","-o",where/"audit-module.o"], check=True)
    exe=where/"storage"
    stub=where/"syscalls.c"
    stub.write_text(FIXTURE)
    subprocess.run([*FLAGS,"-static","-nostdlib","-DPROFILE_TEST","-Wl,--gc-sections,-e,profile_start",
        f"-Wl,--image-base={NATIVE_BASE:#x}",*["-Wl,-u,"+s for s in symbols],
        where/"audit-module.o",SRC/"managed/profile_store.c",SRC/"offline.c",stub,"-o",exe],check=True)
    return lief.parse(str(exe))
class Test:
    def __init__(self,root,elf):
        self.root=root
        self.elf=elf
        self.fd=None
        self.fail=None
        u=self.u=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
        seg=[s for s in elf.segments if s.type==lief.ELF.Segment.TYPE.LOAD]
        extent=max(s.virtual_address+s.virtual_size for s in seg)
        u.mem_map(NATIVE_BASE,(extent-NATIVE_BASE+4095)&~4095)
        u.mem_map(base,0x900000)
        for s in seg:u.mem_write(s.virtual_address,bytes(s.content))
        for name in "open openat close fsync unlinkat renameat write read malloc length_of".split():
            ptr=self.addr(name)
            u.hook_add(UC_HOOK_CODE,self.os_call,name,begin=ptr,end=ptr)
        self.err=self.run("__errno")
        u.mem_write(buf,b"/private\0")
        self.status=self.run("profile_start",buf)&0xffffffff
    def addr(self,n):return self.elf.get_symbol(n).value
    def path(self,addr):
        name=bytes(self.u.mem_read(addr,32)).split(b"\0")[0].decode()
        assert name in ("profile-a.bin","profile-b.bin","profile.pending"),name
        return self.root/name
    def os_call(self,u,pc,size,name):
        a,b,c,d=[u.reg_read(r) for r in (UC_ARM64_REG_X0,UC_ARM64_REG_X1,UC_ARM64_REG_X2,UC_ARM64_REG_X3)]
        result=0
        try:
            if name=="open":result=3
            elif name=="openat":
                assert a==3 and not self.fd
                self.fd=self.path(b).open("xb" if c&1 else "rb")
                result=4
            elif name=="close":
                if a==4:self.fd.close();self.fd=None
            elif name=="length_of":result=0 if a==3 else os.fstat(self.fd.fileno()).st_size
            elif name=="malloc":
                assert 0<a<0x500000
                result=scratch
            elif name=="fsync":
                if a==4:
                    self.fd.flush()
                    os.fsync(self.fd.fileno())
                    if self.fail=="fsync":raise OSError(28,"full")
            elif name=="write":
                if self.fail=="write" and self.fd.tell()>20:raise OSError(28,"full")
                result=self.fd.write(u.mem_read(b,min(c,399)))
            elif name=="read":
                chunk=self.fd.read(min(c,512))
                result=len(chunk)
                if result:u.mem_write(b,chunk)
            elif name=="unlinkat":self.path(b).unlink()
            elif name=="renameat":os.replace(self.path(b),self.path(d))
            else:raise AssertionError(name)
        except OSError as e:
            u.mem_write(self.err,struct.pack("<I",e.errno))
            result=-1
        u.reg_write(UC_ARM64_REG_X0,result&((1<<64)-1))
        u.reg_write(UC_ARM64_REG_PC,u.reg_read(UC_ARM64_REG_LR))
    def run(self,name,arg=0):
        u=self.u
        u.reg_write(UC_ARM64_REG_X0,arg)
        u.reg_write(UC_ARM64_REG_SP,stop-16)
        u.reg_write(UC_ARM64_REG_LR,stop)
        u.emu_start(self.addr(name),stop,count=160000000 if '--stress' in sys.argv else 3000000)
        assert u.reg_read(UC_ARM64_REG_PC)==stop,name
        return u.reg_read(UC_ARM64_REG_X0)
    def call(self,name,*args):
        a,b,d,e,*stack=[*args,*([0]*(8-len(args)))]
        self.u.mem_write(ctx,struct.pack("<10Q",0,a,b,0,rsp,0,0,0,d,e))
        self.u.mem_write(rsp+40,struct.pack("<4Q",*stack))
        self.run(("I_advapi32_dll_" if name in reg else "I_kernel32_dll_")+name,ctx)
        return int.from_bytes(self.u.mem_read(ctx,8),"little")
    def patharg(self,name,target=wide):
        path=name if name.startswith("C:\\Games\\") else guest+"\\"+name
        self.u.mem_write(target,(path+"\0").encode("utf-16le"))
        return target
    def write(self,name,data,flush=False):
        h=self.call("CreateFileW",self.patharg(name),0x40000000,1,0,2)
        assert h!=2**64-1
        self.u.mem_write(buf,data)
        assert self.call("WriteFile",h,buf,len(data),buf+512)
        if flush:assert self.call("FlushFileBuffers",h)
        return h
    def read(self,name):
        h=self.call("CreateFileW",self.patharg(name),0x80000000,1,0,3)
        if h==2**64-1:return None
        assert self.call("ReadFile",h,buf,500,buf+512)
        n=int.from_bytes(self.u.mem_read(buf+512,4),"little")
        assert self.call("CloseHandle",h)
        return bytes(self.u.mem_read(buf,n))
    def registry(self,create=False):
        self.u.mem_write(wide,"Software\\TestProfile\0".encode("utf-16le"))
        self.u.mem_write(wide2,b"option\0")
        if create:assert not self.call("RegCreateKeyW",0x80000001,wide,buf)
        else:assert not self.call("RegOpenKeyExW",0x80000001,wide,0,0,buf)
        h=int.from_bytes(self.u.mem_read(buf,8),"little")
        self.u.mem_write(buf,struct.pack("<II",443 if create else 0,4))
        if create:assert not self.call("RegSetValueExA",h,wide2,0,4,buf,4)
        else:assert not self.call("RegQueryValueExA",h,wide2,0,0,buf,buf+4)
        assert not self.call("RegCloseKey",h)
        assert int.from_bytes(self.u.mem_read(buf,4),"little")==443

def rollback_cases(where,elf):
    for mode in ("fsync","write"):
      for op in ("DeleteFileW","MoveFileExW","CopyFileW","SetFileAttributesW","CreateDirectoryW","RemoveDirectoryW","CloseHandle"):
        root=where/(mode+op)
        root.mkdir()
        x=Test(root,elf)
        assert x.status==0
        x.u.mem_write(wide,(guest+"\0").encode("utf-16le"))
        assert x.call("CreateDirectoryW",wide)
        assert x.call("CloseHandle",x.write("slot.dat",b"OLD"))
        assert x.call("CloseHandle",x.write("tmp.dat",b"NEW"))
        assert x.call("CreateDirectoryW",x.patharg("empty"))
        assert x.call("CloseHandle",x.write("fill.dat",b"x"*1200))
        def read_disk():
          y=Test(root,elf)
          assert y.status==1,y.status
          result=(y.read("slot.dat"),y.read("tmp.dat"),y.call("GetFileAttributesW",y.patharg("slot.dat")),y.call("GetFileAttributesW",y.patharg("folder")),y.call("GetFileAttributesW",y.patharg("empty")))
          del y.u,y
          gc.collect()
          return result
        before=read_disk()
        x.fail=mode
        if op=="DeleteFileW": ret=x.call(op,x.patharg("slot.dat"))
        elif op in ("MoveFileExW","CopyFileW"):ret=x.call(op,x.patharg("tmp.dat"),x.patharg("slot.dat",wide2),int(op=="MoveFileExW"))
        elif op=="SetFileAttributesW":ret=x.call(op,x.patharg("slot.dat"),2)
        elif op=="CreateDirectoryW":ret=x.call(op,x.patharg("folder"))
        elif op=="RemoveDirectoryW":ret=x.call(op,x.patharg("empty"))
        elif op=="CloseHandle":ret=x.call(op,x.write("slot.dat",b"NEW"))
        err=x.call("GetLastError")
        assert not ret and err==112,(op,ret,err)
        assert before==read_disk()
        x.fail=None
        assert x.call("CloseHandle",x.write("other.dat",b"independent"))
        after=read_disk()
        print(mode,op,err,"before/after unrelated save:",[(k,old,new) for k,old,new in zip(("slot","tmp","attrs","folder","empty"),before,after) if old!=new] or "unchanged")
        assert before==after,(mode,op)
        assert Test(root,elf).read("other.dat")==b"independent"
        del x.u,x
        gc.collect()

with tempfile.TemporaryDirectory() as t:
    root=Path(t)
    elf=build(root)
    rollback_cases(root,elf)
    def start(status=1):
        # Unicorn hooks hold references back to the virtual CPU.
        gc.collect()
        test=Test(root,elf)
        assert test.status==status,(test.status,status)
        return test
    first=start(0)
    first.u.mem_write(wide,(guest+"\0").encode("utf-16le"))
    assert first.call("CreateDirectoryW",wide)
    folders=[r"C:\Games\Ori and the Will of The Wisps"+suffix for suffix in (""," Trial")]
    ghosts=r"C:\Games\oriwotw_Data\output\ghosts"
    assert first.call("CreateDirectoryW",first.patharg(ghosts))
    assert first.call("CloseHandle",first.write(ghosts+r"\run.bin",b"replay fixture"))
    for index,folder in enumerate(folders):
        assert first.call("CreateDirectoryW",first.patharg(folder))
        assert first.call("CloseHandle",first.write(folder+r"\test.dat",bytes([index+1])))
    for path in (folders[0]+" Extra",folders[0]+r"\..",r"C:\Games\oriwotw_Data\bad",r"C:\Games\not-a-profile",ghosts+"2",ghosts+r"\..\elsewhere",ghosts+r"\run.bin:alt"):
        assert not first.call("CreateDirectoryW",first.patharg(path))
        assert first.call("CreateFileW",first.patharg(path),0x40000000,1,0,2)==2**64-1
    empty=folders[1]+r"\Empty"
    child=empty+r"\Child"
    for path in (empty,child):assert first.call("CreateDirectoryW",first.patharg(path))
    for path in (folders[0],empty):
        assert not first.call("RemoveDirectoryW",first.patharg(path))
        assert first.call("GetLastError")==145
    assert first.call("GetLongPathNameW",first.patharg(child),0,0)==len(child)+1
    assert first.call("GetLongPathNameW",first.patharg(child),wide,len(child)+1)==len(child)
    assert first.call("RemoveDirectoryW",first.patharg(child))
    assert first.call("RemoveDirectoryW",first.patharg(empty+"\\"))
    assert not first.call("RemoveDirectoryW",first.patharg("C:\\Games\\"))
    assert first.call("GetLastError")==5
    first.registry(True)
    assert first.call("CloseHandle",first.write("slot.tmp",b"partida um"))
    assert first.call("MoveFileExW",first.patharg("slot.tmp"),first.patharg("slot.dat",wide2),1)
    saved=start()
    assert saved.call("GetFileAttributesW",saved.patharg(empty))==0xffffffff
    print("Only empty guest directories removed, nonempty and root protected, long path bounds passed")
    saved.registry()
    assert saved.read(ghosts+r"\run.bin")==b"replay fixture"
    print("Private replay directory restored, sibling, traversal and alternate stream refused")
    for index,folder in enumerate(folders):
        assert saved.read(folder+r"\test.dat")==bytes([index+1])
    print("Both exact game profile directories restored independently, sibling and traversal attempts rejected")
    assert saved.read("slot.dat")==b"partida um" and saved.read("slot.tmp")==None
    print("Restored after fresh ARM64 initialization: directory, HKCU, close and atomic rename")
    saved.write("slot.dat",b"partida dois",flush=True)
    assert start().read("slot.dat")==b"partida dois"
    partial=start()
    partial.write("slot.dat",b"unfinished")
    assert start().read("slot.dat")==b"partida dois"
    assert partial.call("CloseHandle",partial.write("other",b"parallel"))
    after=start()
    assert after.read("other")==b"parallel" and after.read("slot.dat")==b"partida dois"
    print("An unrelated save did not publish the unflushed file")
    for error in ("write","fsync"):
        run=start()
        run.fail=error
        assert not run.call("CloseHandle",run.write("slot.dat",b"lost"))
        assert run.call("GetLastError")==112
        assert start().read("slot.dat")==b"partida dois"
    print("Flush, termination before close, short I/O, simulated ENOSPC and fsync failure passed")
    another=start()
    assert another.call("CloseHandle",another.write("slot.dat",b"partida tres"))
    files=sorted(root.glob("profile-*.bin"),key=lambda p:struct.unpack_from("<I",p.read_bytes(),8)[0])
    assert len(files)==2
    data=bytearray(files[1].read_bytes())
    data[-1]^=1
    files[1].write_bytes(data)
    recovered=start(2)
    assert recovered.read("slot.dat")==b"partida dois"
    assert recovered.call("DeleteFileW",recovered.patharg("slot.dat"))
    assert start().read("slot.dat")==None
    for f in files:f.write_bytes(b"truncated")
    start(0xffffffff)
    assert all(f.read_bytes()==b"truncated" for f in files)
    print("CRC fallback to prior generation, deletion persisted and two damaged slots preserved")
    if "--stress" in sys.argv:
        del first,saved,partial,after,run,another,recovered
        root=root/"stress"
        root.mkdir()
        a=start(0)
        a.u.mem_write(wide,(guest+"\0").encode("utf-16le"))
        assert a.call("CreateDirectoryW",wide)
        for k in range(48):
            assert a.call("CloseHandle",a.write("file%d"%k,bytes([k])*17))
        assert a.call("CreateFileW",a.patharg("file48"),0x40000000,1,0,2)==2**64-1
        assert a.call("GetLastError")==112
        b=start()
        for k in range(48):assert b.read("file%d"%k)==bytes([k])*17
        assert b.call("DeleteFileW",b.patharg("file47"))
        assert b.call("CloseHandle",b.write("file48",b"reused"))
        assert start().read("file48")==b"reused"
        print("48-profile-file limit, refusal of a 49th file and reuse after deletion passed",flush=True)
        for op in ("write","fsync","size"):
            a=start()
            h=a.write("file0",b"incomplete")
            if op=="size":
                assert a.call("SetFilePointer",h,2<<20,0,0)==2<<20
                assert not a.call("WriteFile",h,buf,1,buf+512) and a.call("GetLastError")==112
            else:a.fail=op
            closed=a.call("CloseHandle",h)
            a.fail=None
            assert a.call("CloseHandle",a.write("file1",b"unrelated"))
            b=start()
            assert b.read("file1")==b"unrelated"
            assert b.read("file0")==bytes(17),("Failed replacement surfaced later",op)
            assert not closed
            print("Old data survived failed replacement and an unrelated save:",op,flush=True)
        a=start()
        h=a.write("file3",b"retry")
        a.fail="fsync"
        assert not a.call("FlushFileBuffers",h)
        a.fail=None
        assert a.call("CloseHandle",a.write("file4",b"parallel"))
        assert start().read("file3")==bytes([3])*17
        assert a.call("FlushFileBuffers",h) and a.call("CloseHandle",h)
        assert start().read("file3")==b"retry"
        print("Failed flush stayed private, explicit retry persisted",flush=True)
        a=start()
        size=2<<20
        data=bytes(range(256))*(size//256)
        large=base+0x600000
        a.u.mem_write(large,data)
        h=a.call("CreateFileW",a.patharg("file2"),0x40000000,1,0,2)
        assert a.call("WriteFile",h,large,size,buf+512)
        assert a.call("CloseHandle",h)
        b=start()
        h=b.call("CreateFileW",b.patharg("file2"),0x80000000,1,0,3)
        assert b.call("ReadFile",h,large,size,buf+512)
        assert b.u.mem_read(large,size)==data and b.call("CloseHandle",h)
        print("2 MiB profile file survived a full restart, byte-for-byte")
