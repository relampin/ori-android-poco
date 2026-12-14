// Two checksummed generations, one fixed staging file. No paths from the guest.
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdatomic.h>
#include <string.h>
#include <stdlib.h>
#include <errno.h>
#include <unistd.h>
#include <fcntl.h>
#include <sys/file.h>
#include <sys/stat.h>
#ifndef PROFILE_TEST
#include <jni.h>
#include <android/log.h>
#define NOTE(...) __android_log_print(ANDROID_LOG_INFO,"OriProfile",__VA_ARGS__)
#else
#define NOTE(...) ((void)0)
#endif

extern size_t profile_pack(unsigned char *);
extern int profile_unpack(unsigned char *,size_t,int);
enum { LIMIT=100*1024*1024, MAGIC=0x5356524f, VERSION=1 };
typedef struct {uint32_t magic,version,serial,length,crc;} Header;
static const char *names[2]={"profile-a.bin","profile-b.bin"};
static int dir=-1,active=-1,loaded;
static _Atomic unsigned sequence,failed;
static uint32_t checksum(const void *raw,size_t length,uint32_t crc){
    static uint32_t table[256];
    if(!table[1]){
        for(unsigned i=0;i<256;i++){
            uint32_t v=i;
            for(int b=0;b<8;b++)v=(v>>1)^((v&1)?0xedb88320u:0);
            table[i]=v;
        }
    }
    const unsigned char *p=raw;
    while(length--)crc=(crc>>8)^table[(crc^*p++)&255];
    return crc;
}
static uint32_t crc_of(Header *h,unsigned char *bytes){
    return ~checksum(bytes,h->length,checksum(h,offsetof(Header,crc),~0u));
}
static int transfer(int fd,void *bytes,size_t n,int writing){
    unsigned char *p=bytes;
    while(n){
        ssize_t k=writing?write(fd,p,n):read(fd,p,n);
        if(k<0 && errno==EINTR)continue;
        if(k<=0)return 0;
        p+=k;n-=k;
    }
    return 1;
}
static int begin(const char *path){
    if(!path || path[0]!='/')return 0;
    int fd=open(path,O_DIRECTORY|O_NOFOLLOW|O_RDONLY|O_CLOEXEC);
    struct stat st;
    if(fd<0)return 0;
    if(fstat(fd,&st) || st.st_uid!=geteuid() || (st.st_mode&0022) || flock(fd,LOCK_EX|LOCK_NB)){
        close(fd);return 0;
    }
    dir=fd;return 1;
}
static int fetch(unsigned slot,Header *h,unsigned char **data){
    int fd=openat(dir,names[slot],O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
    if(fd<0)return errno==ENOENT?0:-2;
    struct stat st;
    int result=-1;
    if(fstat(fd,&st) || !S_ISREG(st.st_mode) || st.st_uid!=geteuid())result=-2;
    else if(st.st_size>=(off_t)sizeof *h){
        if(!transfer(fd,h,sizeof *h,0))result=-2;
        else if(h->magic==MAGIC && h->version!=VERSION)result=-2;
        else if(h->length<=LIMIT && sizeof *h+h->length==(uint64_t)st.st_size){
            *data=malloc(h->length?h->length:1);
            result=*data && transfer(fd,*data,h->length,0)?1:-2;
        }
    }
    close(fd);
    return result;
}
static int publish(unsigned slot,Header *h,unsigned char *data){
    const char *pending="profile.pending";
    if(unlinkat(dir,pending,0) && errno!=ENOENT)return 0;
    int fd=openat(dir,pending,O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC|O_NOFOLLOW,0600);
    if(fd<0)return 0;
    int ok=transfer(fd,h,sizeof *h,1) && transfer(fd,data,h->length,1) && !fsync(fd);
    if(close(fd))ok=0;
    if(ok && !renameat(dir,pending,dir,names[slot]))return fsync(dir)==0;
    unlinkat(dir,pending,0);return 0;
}
// Fail closed on I/O errors and unknown schemas. Do not overwrite unreadable data.
int profile_start(const char *path){
    if(dir!=-1 || !begin(path))return -2;
    unsigned best=0;
    int selected=-1,damaged=0;
    for(unsigned i=0;i<2;i++){
        Header h={0};unsigned char *p=NULL;
        int r=fetch(i,&h,&p);
        if(r==-2){free(p);return -2;}
        if(r){
            if(r>0 && h.magic==MAGIC && h.version==VERSION && h.serial && h.length<=LIMIT &&
               h.crc==crc_of(&h,p) && profile_unpack(p,h.length,0)){
                if(h.serial>best){best=h.serial;selected=i;}
            }else damaged=1;
        }
        free(p);
    }
    if(selected<0 && damaged)return -1;
    if(selected>=0){
        Header h={0};unsigned char *p=NULL;
        int valid=fetch(selected,&h,&p)==1 && h.magic==MAGIC && h.version==VERSION &&
            h.serial==best && h.length<=LIMIT && h.crc==crc_of(&h,p) &&
            profile_unpack(p,h.length,0) && profile_unpack(p,h.length,1);
        free(p);
        if(!valid)return -2;
    }
    loaded=1;active=selected;
    atomic_store(&sequence,best);
    NOTE("Ready generation=%u recovered=%d",best,damaged);
    return damaged?2:selected<0?0:1;
}
int host_profile_save(void){
    // Offscreen probes never receive the app-private path.
    if(dir<0)return 1;
    if(!loaded)return 0;
    unsigned next=atomic_load(&sequence)+1;
    size_t n=profile_pack(NULL);
    unsigned char *p=(n>LIMIT || !next)?NULL:malloc(n);
    int slot=active==0?1:0;
    int ok=0;
    if(p && profile_pack(p)==n){
        Header h={MAGIC,VERSION,next,(unsigned)n,0};
        h.crc=crc_of(&h,p);
        ok=publish(slot,&h,p);
        if(ok){active=slot;atomic_store(&sequence,next);}
    }
    free(p);
    atomic_store(&failed,!ok);
    NOTE("Checkpoint generation=%u bytes=%zu success=%d",next,n,ok);
    return ok;
}
#ifndef PROFILE_TEST
JNIEXPORT jint JNICALL Java_com_poiopro_orinative_MainActivity_openProfile(JNIEnv *e,jclass cls,jstring path){
    if(!path)return -2;
    const char *p=(*e)->GetStringUTFChars(e,path,NULL);
    if(!p)return -2;
    int result=profile_start(p);
    (*e)->ReleaseStringUTFChars(e,path,p);
    return result;
}
JNIEXPORT jlong JNICALL Java_com_poiopro_orinative_MainActivity_profileStatus(JNIEnv *e,jclass cls){
    return atomic_load(&failed)?-1:(jlong)atomic_load(&sequence);
}
#endif
