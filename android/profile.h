#pragma once
// Compact checkpoint of private Win32 data. No CPU addresses, file handles,
// engine logs, scene bytes or Android paths are part of this format.
// The host uses the codec only between guest calls on its single guest thread.
typedef struct { unsigned char *p; size_t n; } ProfileCursor;
static int profile_get(ProfileCursor *s,void *dst,size_t n){
    if(n>s->n)return 0;
    if(dst && n)memcpy(dst,s->p,n);
    s->p+=n;s->n-=n;return 1;
}
static void profile_add(ProfileCursor *s,const void *src,size_t n){
    if(s->p && n)memcpy(s->p+s->n,src,n);
    s->n+=n;
}
size_t profile_pack(unsigned char *out){
    ProfileCursor s={out,0};
    unsigned files=0,nk=0,nv=0;
    for(unsigned i=0;i<TEMP_COUNT;i++)files+=!!(editing[i]?prior[i].name[0]:temporary[i].name[0]);
    for(unsigned i=0;i<32;i++)nk+=!!guest_keys[i].root;
    for(unsigned i=0;i<256;i++)nv+=!!values[i].key;
    unsigned counts[]={dir_count,files,nk,nv};
    profile_add(&s,counts,sizeof counts);
    profile_add(&s,dirs,dir_count*sizeof dirs[0]);
    for(unsigned i=0;i<TEMP_COUNT;i++){
        SessionFile *f=editing[i]?prior+i:temporary+i;
        if(!f->name[0])continue;
        profile_add(&s,f,offsetof(SessionFile,data)+f->size);
    }
    for(unsigned i=0;i<32;i++)if(guest_keys[i].root){
        profile_add(&s,&i,4);
        profile_add(&s,guest_keys[i].name,sizeof guest_keys[i].name);
    }
    for(unsigned i=0;i<256;i++)if(values[i].key)
        profile_add(&s,values+i,offsetof(RegValue,bytes)+values[i].size);
    return s.n;
}
static int canonical(const char *path){
    char tmp[260]={0};
    if(path[259] || !profile_path(G(path),0,tmp))return 0;
    for(int i=0;i<260;i++)if(path[i]!=tmp[i])return 0;
    return !log_path(G(path),0);
}
// Validate the full payload before modifying any guest state. Called on a
// pristine guest only. The private directory is never used for guest path lookup.
int profile_unpack(unsigned char *data,size_t len,int apply){
    ProfileCursor s={data,len};
    unsigned n[4],keys=0;
    if(!profile_get(&s,n,sizeof n) || n[0]>24 || n[1]>TEMP_COUNT || n[2]>32 || n[3]>256)return 0;
    const char *paths[TEMP_COUNT+24];
    for(unsigned i=0;i<n[0]+n[1];i++){
        const char *p=(const char*)s.p;
        if(!profile_get(&s,NULL,260) || !canonical(p))return 0;
        for(unsigned j=0;j<i;j++)if(match_path(G(p),paths[j],0))return 0;
        paths[i]=p;
        if(i<n[0]){
            if(apply)memcpy(dirs[i],p,260);
        }else{
            unsigned size,attr;
            if(!profile_get(&s,&size,4) || !profile_get(&s,&attr,4) || size>TEMP_BYTES ||
               (attr&~7u)!=0x20 || !profile_get(&s,NULL,size))return 0;
            if(apply)memcpy(&temporary[i-n[0]],p,offsetof(SessionFile,data)+size);
        }
    }
    for(unsigned i=0;i<n[2];i++){
        unsigned key;
        uint16_t name[260];
        if(!profile_get(&s,&key,4) || key>=32 || (keys&(1u<<key)) ||
           !profile_get(&s,name,sizeof name) || name[259] || !name[0])return 0;
        keys|=1u<<key;
        if(apply){
            guest_keys[key].root=0x80000001u;
            guest_keys[key].refs=0;
            memcpy(guest_keys[key].name,name,sizeof name);
        }
    }
    for(unsigned i=0;i<n[3];i++){
        unsigned char *start=s.p;
        unsigned key,type,size;
        uint16_t name[260];
        if(!profile_get(&s,&key,4) || !key || key>32 || !(keys&(1u<<(key-1))) ||
           !profile_get(&s,&type,4) || !profile_get(&s,&size,4) || size>8192 ||
           !profile_get(&s,name,sizeof name) || name[259] || !profile_get(&s,NULL,size))return 0;
        if(apply)memcpy(values+i,start,offsetof(RegValue,bytes)+size);
    }
    if(s.n)return 0;
    if(apply)dir_count=n[0];
    return 1;
}
extern int host_profile_save(void) __attribute__((weak));
static int profile_commit(void){
    if(!profile_dirty || !host_profile_save)return 1;
    if(!host_profile_save())return 0;
    profile_dirty=0;
    return 1;
}
