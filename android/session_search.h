#pragma once
// Only enumerate known virtual entries, never directories on the host.
enum {SEARCH_BASE=0x6800,SEARCH_SLOTS=16};
typedef struct {unsigned active,index,split;char filter[260];} SessionSearch;
static SessionSearch searches[SEARCH_SLOTS];
static int pattern_accepts(const char *pattern,const char *name){
    if(match_path(G(pattern),"*.*",0))return 1;
    const char *star=NULL,*retry=NULL;
    while(*name){
        if(*pattern=='*'){star=++pattern;retry=name;continue;}
        if(*pattern=='?' || *pattern==*name){name++;pattern++;continue;}
        if(!star)return 0;
        pattern=star;name=++retry;
    }
    while(*pattern=='*')pattern++;
    return !*pattern;
}
static int search_one(SessionSearch *s,uint64_t output){
    unsigned packed=sizeof shared307/sizeof *shared307;
    while(s->index<TEMP_COUNT+24+SCENE_COUNT+packed){
        unsigned n=s->index++,flags=0x21,size=0;
        const char *path;
        char item[72];
        if(n<TEMP_COUNT){
            SessionFile *f=&temporary[n];
            if(!f->name[0])continue;
            path=f->name;flags=f->attributes;size=f->size;
        }else if(n<TEMP_COUNT+24){
            n-=TEMP_COUNT;
            if(n>=dir_count)continue;
            flags=16;path=dirs[n];
        }else if(n<TEMP_COUNT+24+SCENE_COUNT){
            n-=TEMP_COUNT+24;
            if(!scene_paths[n] || !scene_inputs[n])continue;
            path=scene_paths[n];size=scene_sizes[n];
        }else{
            n-=TEMP_COUNT+24+SCENE_COUNT;
            if(!shared307[n].size || !scene_ready(SHARED_307,shared307[n]))continue;
            size=shared307[n].size;
            const char prefix[]="c:\\games\\oriwotw_data\\sharedassets";
            unsigned j=sizeof(prefix)-1;memcpy(item,prefix,j);
            if(n>=100)item[j++]='0'+n/100;
            if(n>=10)item[j++]='0'+n/10%10;
            item[j++]='0'+n%10;
            memcpy(item+j,".assets",8);
            path=item;
        }
        unsigned pos=0;
        while(pos<s->split && path[pos] && path[pos]==s->filter[pos])pos++;
        if(pos!=s->split)continue;
        path+=pos;
        unsigned len=0;while(path[len] && path[len]!='\\')len++;
        if(!len || path[len] || !pattern_accepts(s->filter+pos,path))continue;
        memset(PTR(output),0,592);
        wr32(output,flags);wr32(output+32,size);
        wr64(output+20,flags==0x21?SETTINGS_TIME:state.host.filetime);
        for(unsigned i=0;i<len;i++)wr16(output+44+i*2,path[i]);
        return 1;
    }
    return 0;
}
static void first_file(CPU *c,uint64_t name,uint64_t output){
    if(!name || !output){guest_local.last_error=87;RET(UINT64_MAX);return;}
    unsigned index=0;
    while(index<SEARCH_SLOTS && searches[index].active)index++;
    if(index==SEARCH_SLOTS){guest_local.last_error=4;RET(UINT64_MAX);return;}
    SessionSearch *s=searches+index;
    s->split=s->index=0;
    for(unsigned i=0;;i++){
        unsigned ch=rd16(name+2*i);
        if(i>=260 || ch>126 || (ch && ch<32)){guest_local.last_error=123;RET(UINT64_MAX);return;}
        if(ch=='/')ch='\\';
        if(ch=='\\')s->split=i+1;
        if(ch>='A' && ch<='Z')ch+=32;
        s->filter[i]=ch;
        if(!ch)break;
    }
    if(!s->split || !search_one(s,output)){
        guest_local.last_error=match_path(name,"c:\\games\\oriwotw_data\\unitysubsystems\\*",1)?3:2;
        RET(UINT64_MAX);return;
    }
    s->active=1;RET(SEARCH_BASE+index);
}
K(FindFirstFileExW){
    if(A1>1 || A3){guest_local.last_error=87;RET(UINT64_MAX);return;}
    first_file(c,A0,A2);
}
K(FindFirstFileW){first_file(c,A0,A1);}
K(FindNextFileW){
    if(!A1 || A0-SEARCH_BASE>=SEARCH_SLOTS || !searches[A0-SEARCH_BASE].active){guest_local.last_error=6;RET(0);return;}
    if(!search_one(searches+(A0-SEARCH_BASE),A1)){guest_local.last_error=18;RET(0);return;}
    RET(1);
}
K(FindClose){
    if(A0-SEARCH_BASE>=SEARCH_SLOTS || !searches[A0-SEARCH_BASE].active){guest_local.last_error=6;RET(0);return;}
    searches[A0-SEARCH_BASE].active=0;RET(1);
}
