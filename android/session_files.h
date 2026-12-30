#pragma once
// Private guest files. The Android host can checkpoint the virtual profile. No guest pathname is passed to Android.
// A file has one shared size and one cursor per independent open.
enum { TEMP_COUNT=48,TEMP_BYTES=2*1024*1024 };
typedef struct SessionFile {
    char name[260];
    unsigned size,attributes;
    unsigned char data[TEMP_BYTES];
} SessionFile;
static SessionFile temporary[TEMP_COUNT];
// A registry update or a second save may commit while the first is still
// being written. Preserve its last closed/flushed version in that case.
static SessionFile prior[TEMP_COUNT];
static unsigned char editing[TEMP_COUNT],rejected[TEMP_COUNT];
static void session_edit(SessionFile *entry){
    unsigned i=entry-temporary;
    if(editing[i])return;
    editing[i]=1;rejected[i]=0;
    if(!entry->name[0])prior[i].name[0]=0;
    else memcpy(prior+i,entry,offsetof(SessionFile,data)+entry->size);
}
// An oversized replacement cannot be published by a later successful write
// to a different file. This matters after CREATE_ALWAYS truncated the live copy.
static void session_reject_replace(SessionFile *entry){
    unsigned i=entry-temporary;
    if(editing[i] && prior[i].name[0])rejected[i]=1;
}
static int session_flush(SessionFile *entry,int closing){
    unsigned i=entry-temporary;
    if(!editing[i])return profile_commit();
    int ok=0;
    if(!rejected[i]){
        editing[i]=0;
        profile_dirty=1;
        ok=profile_commit();
    }
    if(!ok){
        // FlushFileBuffers can be retried. Until it succeeds only the last
        // good bytes may be included when committing other profile changes.
        if(!closing){editing[i]=1;return 0;}
        if(prior[i].name[0])
            memcpy(entry,prior+i,offsetof(SessionFile,data)+prior[i].size);
        else {entry->name[0]=0;entry->size=0;entry->attributes=0;}
    }
    editing[i]=0;rejected[i]=0;
    if(host_clear_pages && prior[i].name[0] && prior[i].size>=65536)
        host_clear_pages(G(prior[i].data),prior[i].size);
    return ok;
}

static int session_path(uint64_t name,int wide,char *path){
    if(log_path(name,wide))return 0;
    int at=profile_path(name,wide,path);
    if(!at || at==sizeof("c:\\games\\")-1 || root_path(G(path),0))return 0;
    path[at-1]=0;
    int ok=root_path(G(path),0);
    path[at-1]='\\';
    return ok;
}
static SessionFile *session_find(const char *name){
    for(unsigned i=0;i<TEMP_COUNT;i++)
        if(temporary[i].name[0] && match_path(G(name),temporary[i].name,0))return temporary+i;
    return NULL;
}
static SessionFile *session_free(void){
    for(unsigned i=0;i<TEMP_COUNT;i++)if(!temporary[i].name[0])return temporary+i;
    return NULL;
}
static SessionFile *session_lookup(uint64_t name,int wide){
    char path[260];
    return profile_path(name,wide,path)?session_find(path):NULL;
}
static int session_busy(SessionFile *f){
    for(unsigned i=0;i<FILE_LIMIT;i++)if(handles[i].live && handles[i].session==f)return 1;
    return 0;
}
static void session_open(CPU *c,const char *path){
    unsigned how=AN(4),share=A2&7,write=!!(A1&0x50000006u),read=!!(A1&0x90000001u);
    SessionFile *entry=session_find(path);
    unsigned existing=entry!=NULL;
    if(how<1 || how>5 || (AN(5)&0x44000000u)){guest_local.last_error=87;RET(UINT64_MAX);return;}
    if(!existing && (how==3 || how==5)){guest_local.last_error=2;RET(UINT64_MAX);return;}
    if(existing && how==1){guest_local.last_error=80;RET(UINT64_MAX);return;}
    if((!write && (!existing || how==2 || how==5)) || (existing && write && (entry->attributes&1))){
        guest_local.last_error=5;RET(UINT64_MAX);return;
    }
    if(!entry)entry=session_free();
    if(!entry){guest_local.last_error=112;RET(UINT64_MAX);return;}
    ConfigFile *slot=NULL;
    for(unsigned i=0;i<FILE_LIMIT;i++){
        ConfigFile *f=handles+i;
        if(!f->live){if(!slot)slot=f;continue;}
        if(f->session!=entry)continue;
        if((write && !(f->sharing&2)) || (read && !(f->sharing&1)) ||
           (f->writable && !(share&2)) || (f->reading && !(share&1))){
            guest_local.last_error=32; RET(UINT64_MAX);return;
        }
    }
    if(!slot){guest_local.last_error=4;RET(UINT64_MAX);return;}
    if(!existing || how==2 || how==5)session_edit(entry);
    if(!existing){
        memcpy(entry->name,path,260);
        entry->attributes=0x20;
    }
    if(!existing || how==2 || how==5)entry->size=0;
    *slot=(ConfigFile){0,0,entry->data,entry->size,NULL,write,read,share,entry};
    guest_local.last_error=existing && (how==2 || how==4)?183:0;
    RET(bind_file(slot));
}
static ConfigFile *opened(uint64_t h);
K(SetEndOfFile){
    ConfigFile *f=opened(A0);
    if(!f || !f->writable || !f->session){guest_local.last_error=f?5:6;RET(0);return;}
    if(f->pos>TEMP_BYTES){session_reject_replace(f->session);guest_local.last_error=112;RET(0);return;}
    session_edit(f->session);
    if(f->pos>f->size)memset(f->session->data+f->size,0,f->pos-f->size);
    f->session->size=f->size=f->pos;RET(1);
}
K(SetFileAttributesW){
    SessionFile *f=session_lookup(A0,1);
    if(!f){guest_local.last_error=2;RET(0);return;}
    unsigned dirty=profile_dirty,old=f->attributes;
    f->attributes=0x20|(A1&7);profile_changed(c);
    if(!c->rax){f->attributes=old;profile_dirty=dirty;}
}
static void transfer_session(CPU *c,int move){
    char name[260]={0};
    SessionFile *from=session_lookup(A0,1);
    if(!from){guest_local.last_error=2;RET(0);return;}
    if(!session_path(A1,1,name) || (move && (A2&~11u))){guest_local.last_error=5;RET(0);return;}
    SessionFile *to=session_find(name);
    if(to && (move?!(A2&1):!!A2)){guest_local.last_error=move?183:80;RET(0);return;}
    if(to==from || (to && (to->attributes&1))){guest_local.last_error=5;RET(0);return;}
    if((to && session_busy(to)) || session_busy(from)){guest_local.last_error=32;RET(0);return;}
    unsigned dirty=profile_dirty;
    if(move){
        char old[260],first=to?to->name[0]:0;
        memcpy(old,from->name,sizeof old);
        if(to)to->name[0]=0;
        memcpy(from->name,name,260);
        profile_changed(c);
        if(!c->rax){
            memcpy(from->name,old,sizeof old);
            if(to)to->name[0]=first;
            profile_dirty=dirty;
        }
    }else{
        if(!to)to=session_free();
        if(!to){guest_local.last_error=112;RET(0);return;}
        // Reuse the existing closed-file rollback buffer, never a 2 MiB stack copy.
        session_edit(to);
        memcpy(to->name,name,260);
        to->size=from->size;
        to->attributes=from->attributes;
        memcpy(to->data,from->data,from->size);
        if(!session_flush(to,1)){
            profile_dirty=dirty;
            guest_local.last_error=112;RET(0);return;
        }
        RET(1);
    }
}
K(MoveFileExW){transfer_session(c,1);}
K(CopyFileW){transfer_session(c,0);}
