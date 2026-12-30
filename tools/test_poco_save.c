// Real Android filesystem, isolated synthetic profile. No app path or player input.
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>
#include "cpu.h"

extern int profile_start(const char *);
_Noreturn void boot_stop(unsigned code,const char *detail,uint64_t at,uint64_t extra){
    _exit(200);
}
extern ssize_t __real_write(int,const void *,size_t);
extern int __real_fsync(int);
static int failure;
ssize_t __wrap_write(int fd,const void *p,size_t n){
    if(failure==1 && n>20){failure=0;errno=ENOSPC;return -1;}
    return __real_write(fd,p,n);
}
int __wrap_fsync(int fd){
    if(failure==2){failure=0;errno=ENOSPC;return -1;}
    return __real_fsync(fd);
}
#define API(name) extern void I_kernel32_dll_##name(CPU *)
API(CreateDirectoryW); API(RemoveDirectoryW); API(GetFileAttributesW);
API(CreateFileW); API(WriteFile); API(ReadFile); API(CloseHandle);
API(DeleteFileW); API(MoveFileExW); API(CopyFileW); API(SetFileAttributesW); API(GetLastError);
static uint64_t invoke(void (*fn)(CPU *),uint64_t a,uint64_t b,uint64_t d,uint64_t e,uint64_t fifth){
    CPU ctx={0};
    uint64_t stack[16]={0};
    uint64_t regs[]={0,a,b,0,(uintptr_t)stack,0,0,0,d,e};
    memcpy(&ctx,regs,sizeof regs);
    stack[5]=fifth;
    fn(&ctx);
    uint64_t result;
    memcpy(&result,&ctx,sizeof result);
    return result;
}
#define CALL(name,a,b,c,d,e) invoke(I_kernel32_dll_##name,(uintptr_t)(a),(uintptr_t)(b),(uintptr_t)(c),(uintptr_t)(d),(uintptr_t)(e))
#define ONE(name,a) CALL(name,a,0,0,0,0)
#define REQUIRE(expr) do{if(!(expr))return __LINE__;}while(0)
#define ROOT u"C:\\Users\\Player\\AppData\\Local\\VirtualGame"
#define SLOT ROOT u"\\slot.dat"
#define TMP ROOT u"\\tmp.dat"
#define EMPTY ROOT u"\\empty"
#define NEWDIR ROOT u"\\folder"
#define OTHER ROOT u"\\other.dat"
static uint64_t edit(const uint16_t *path,const char *s){
    uint64_t h=CALL(CreateFileW,path,0x40000000,1,0,2);
    uint32_t n=0;
    if(h==UINT64_MAX || !CALL(WriteFile,h,s,strlen(s),&n,0) || n!=strlen(s))return UINT64_MAX;
    return h;
}
static int equals(const uint16_t *path,const char *s){
    uint64_t h=CALL(CreateFileW,path,0x80000000,1,0,3);
    char data[64];
    uint32_t n=0;
    return h!=UINT64_MAX && CALL(ReadFile,h,data,sizeof data,&n,0) && ONE(CloseHandle,h)
        && n==strlen(s) && !memcmp(data,s,n);
}
static int check(const char *path,int mode,int op,int reopen){
    REQUIRE(profile_start(path)==reopen);
    if(!reopen){
        REQUIRE(ONE(CreateDirectoryW,ROOT));
        REQUIRE(ONE(CloseHandle,edit(SLOT,"OLD")));
        REQUIRE(ONE(CloseHandle,edit(TMP,"NEW")));
        REQUIRE(ONE(CreateDirectoryW,EMPTY));
        uint64_t h=op==6?edit(SLOT,"NEW"):0,ret;
        REQUIRE(h!=UINT64_MAX);
        failure=mode;
        switch(op){
        case 0:ret=ONE(DeleteFileW,SLOT);break;
        case 1:ret=CALL(MoveFileExW,TMP,SLOT,1,0,0);break;
        case 2:ret=CALL(CopyFileW,TMP,SLOT,0,0,0);break;
        case 3:ret=CALL(SetFileAttributesW,SLOT,2,0,0,0);break;
        case 4:ret=ONE(CreateDirectoryW,NEWDIR);break;
        case 5:ret=ONE(RemoveDirectoryW,EMPTY);break;
        default:ret=ONE(CloseHandle,h);break;
        }
        REQUIRE(!failure && !ret && ONE(GetLastError,0)==112);
        REQUIRE(ONE(CloseHandle,edit(OTHER,"independent")));
    }
    REQUIRE(equals(SLOT,"OLD") && equals(TMP,"NEW") && equals(OTHER,"independent"));
    REQUIRE(ONE(GetFileAttributesW,SLOT)==0x20);
    REQUIRE(ONE(GetFileAttributesW,EMPTY)==0x10);
    REQUIRE((unsigned)ONE(GetFileAttributesW,NEWDIR)==UINT32_MAX);
    return 0;
}
int main(void){
    static const char *ops[]={"delete","move","copy","attributes","mkdir","rmdir","close"};
    int failed=0;
    for(int mode=1;mode<=2;mode++)for(int op=0;op<7;op++){
        char path[]="/data/local/tmp/ori-profile-XXXXXX";
        if(!mkdtemp(path))return 2;
        int fd=open(path,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
        if(fd<0)return 3;
        int status=0,stage=0;
        for(;stage<2;stage++){
            pid_t child=fork();
            if(!child)_exit(check(path,mode,op,stage));
            if(child<0 || waitpid(child,&status,0)!=child){status=-1;break;}
            if(status)break;
        }
        const char *files[]={"profile-a.bin","profile-b.bin","profile.pending"};
        for(int i=0;i<3;i++)if(unlinkat(fd,files[i],0) && errno!=ENOENT)failed++;
        close(fd);
        if(rmdir(path))failed++;
        if(status)failed++;
        printf("%s %s stages=%d status=%d\n",mode==1?"write":"fsync",ops[op],stage,status);
    }
    printf("failures=%d\n",failed);
    return 0;
}
