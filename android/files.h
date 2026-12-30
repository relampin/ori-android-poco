#pragma once
// Only paths in the loader's private Win64 namespace are recognized here.
// No guest path is forwarded to Android or to the host filesystem.
unsigned settings_queries,settings_bytes,scene_total_read;
const unsigned char *settings_input;
#include "engine_files.h"
const unsigned char *engine_inputs[ENGINE_COUNT];
unsigned engine_read[ENGINE_COUNT];
// Optional, externally selected read-only files. The APK includes no scene data.
#include "scene.h"
const unsigned char *scene_inputs[SCENE_COUNT];
unsigned scene_read[SCENE_COUNT],scene_sizes[SCENE_COUNT];
uint64_t scene_queries[SCENE_WORDS];
static const char *const scene_paths[SCENE_COUNT]={
    "c:\\games\\oriwotw_data\\level0",
    "c:\\games\\oriwotw_data\\sharedassets0.assets",
    "c:\\games\\oriwotw_data\\globalgamemanagers.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets0.assets.ress",
    "c:\\games\\oriwotw_data\\resources.assets",
    "c:\\games\\oriwotw_data\\resources.assets.ress",
    "c:\\games\\oriwotw_data\\level307",
    "c:\\games\\oriwotw_data\\sharedassets307.assets",
    NULL, // read-only subfiles indexed by shared307.inc
    "c:\\games\\oriwotw_data\\level2",
    "c:\\games\\oriwotw_data\\level304",
    "c:\\games\\oriwotw_data\\level305",
    "c:\\games\\oriwotw_data\\sharedassets304.assets",
    "c:\\games\\oriwotw_data\\sharedassets2.resource",
    "c:\\games\\oriwotw_data\\sharedassets2.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets5.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets8.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets19.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets35.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets51.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets1.assets",
    "c:\\games\\oriwotw_data\\sharedassets41.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets68.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets302.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets1.assets.ress",
    "c:\\games\\oriwotw_data\\level3",
    "c:\\games\\oriwotw_data\\level4",
    "c:\\games\\oriwotw_data\\level5",
    "c:\\games\\oriwotw_data\\sharedassets3.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets4.assets",
    "c:\\games\\oriwotw_data\\level4.ress",
    "c:\\games\\oriwotw_data\\level5.ress",
    "c:\\games\\oriwotw_data\\sharedassets4.assets.ress",
    "c:\\games\\oriwotw_data\\level302",
    "c:\\games\\oriwotw_data\\level302.ress",
    "c:\\games\\oriwotw_data\\level303",
    "c:\\games\\oriwotw_data\\sharedassets24.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets77.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets88.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets240.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets303.assets.ress",
    "c:\\games\\oriwotw_data\\level8",
    "c:\\games\\oriwotw_data\\level8.ress",
    "c:\\games\\oriwotw_data\\sharedassets6.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets7.assets.ress",
    "c:\\games\\oriwotw_data\\level70",
    "c:\\games\\oriwotw_data\\level70.ress",
    "c:\\games\\oriwotw_data\\sharedassets65.assets",
    "c:\\games\\oriwotw_data\\sharedassets16.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets17.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets22.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets37.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets52.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets56.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets59.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets66.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets69.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets70.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets65.assets.ress",
    "c:\\games\\oriwotw_data\\level288",
    "c:\\games\\oriwotw_data\\level288.ress",
    "c:\\games\\oriwotw_data\\level296",
    "c:\\games\\oriwotw_data\\level296.ress",
    "c:\\games\\oriwotw_data\\sharedassets10.assets",
    "c:\\games\\oriwotw_data\\sharedassets101.assets",
    "c:\\games\\oriwotw_data\\sharedassets129.assets",
    "c:\\games\\oriwotw_data\\sharedassets266.assets",
    "c:\\games\\oriwotw_data\\sharedassets276.assets",
    "c:\\games\\oriwotw_data\\sharedassets288.assets",
    "c:\\games\\oriwotw_data\\sharedassets281.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets288.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets296.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets266.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets36.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets42.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets44.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets47.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets78.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets243.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets267.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets14.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets21.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets25.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets30.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets43.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets45.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets49.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets57.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets72.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets73.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets75.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets76.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets79.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets82.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets92.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets97.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets98.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets101.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets105.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets107.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets115.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets121.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets122.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets129.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets134.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets155.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets156.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets157.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets158.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets159.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets160.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets209.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets220.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets236.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets270.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets274.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets275.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets276.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets283.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets289.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets290.assets.ress",
    "c:\\games\\oriwotw_data\\level301",
    "c:\\games\\oriwotw_data\\level299",
    "c:\\games\\oriwotw_data\\level301.ress",
    "c:\\games\\oriwotw_data\\level299.ress",
    "c:\\games\\oriwotw_data\\sharedassets291.assets",
    "c:\\games\\oriwotw_data\\sharedassets71.assets",
    "c:\\games\\oriwotw_data\\sharedassets301.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets299.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets96.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets64.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets223.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets94.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets252.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets272.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets87.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets117.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets164.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets162.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets119.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets292.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets183.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets216.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets273.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets161.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets106.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets196.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets181.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets269.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets26.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets221.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets113.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets89.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets180.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets219.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets127.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets260.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets277.assets.ress",
    "c:\\games\\oriwotw_data\\sharedassets71.assets.ress",
};
unsigned config_opens,config_bytes,info_bytes;
char last_lookup[260];
static int match_path(uint64_t name,const char *expected,int wide) {
    if(!name) return 0;
    while(1) {
        unsigned ch=wide?rd16(name):rd8(name);
        if(ch=='/') ch='\\';
        if(ch>='A' && ch<='Z') ch+='a'-'A';
        if(ch!=(unsigned char)*expected++) return 0;
        if(!ch) return 1;
        name+=wide?2:1;
    }
}
typedef struct { unsigned offset,size; } ScenePart;
static const ScenePart shared307[]={
#define SHARED(n,start,len,hash) [n]={start,len},
#include "shared307.inc"
#undef SHARED
};
static unsigned part_number(uint64_t name,int wide){
    if(!name)return 0;
    unsigned step=wide?2:1;
    const char *p=scene_paths[1];
    unsigned first=wide?rd16(name):rd8(name);
    if(first=='o' || first=='O')p+=9;
    for(;*p!='0';p++,name+=step){
        unsigned ch=wide?rd16(name):rd8(name);
        if(ch=='/')ch='\\';
        if(ch>='A' && ch<='Z')ch+=32;
        if(ch!=(unsigned)*p)return 0;
    }
    unsigned n=0;
    for(unsigned k=0;k<3;k++){
        unsigned digit=wide?rd16(name):rd8(name);
        if(digit<'0'||digit>'9')break;
        if(!k && digit=='0')return 0;
        n=n*10+(digit-'0');name+=step;
    }
    if(n>=sizeof(shared307)/sizeof(*shared307) || !shared307[n].size || !match_path(name,".assets",wide))return 0;
    return n;
}
static int scene_index(uint64_t name,int wide,ScenePart *out){
    if(!name)return -1;
    // Validate the common root once, then compare the leaf in local memory.
    // Both Win64 absolute and game-relative paths use the same scene table.
    static const char root[]="c:\\games\\oriwotw_data\\";
    unsigned step=wide?2:1;
    unsigned first=wide?rd16(name):rd8(name);
    uint64_t addr=name;
    for(unsigned j=(first=='o'||first=='O')?9:0;root[j];j++,addr+=step){
        unsigned ch=wide?rd16(addr):rd8(addr);
        if(ch=='/')ch='\\';
        if(ch>='A' && ch<='Z')ch+=32;
        if(ch!=(unsigned)root[j])return -1;
    }
    char leaf[64];
    for(unsigned j=0;;j++,addr+=step){
        if(j>=sizeof leaf)return -1;
        unsigned ch=wide?rd16(addr):rd8(addr);
        if(ch>127 || ch=='/' || ch=='\\')return -1;
        if(ch>='A' && ch<='Z')ch+=32;
        leaf[j]=(char)ch;
        if(!ch)break;
    }
    for(unsigned i=0;i<SCENE_COUNT;i++) if(scene_paths[i]){
        const char *p=scene_paths[i]+sizeof(root)-1;
        unsigned j=0;
        while(leaf[j] && leaf[j]==p[j])j++;
        if(leaf[j]!=p[j])continue;
        scene_queries[i/SCENE_WORD_BITS]|=scene_bit(i);
        *out=(ScenePart){0,scene_sizes[i]};
        return i;
    }
    unsigned n=part_number(name,wide);
    if(!n)return -1;
    *out=shared307[n];
    scene_queries[SHARED_307/SCENE_WORD_BITS]|=scene_bit(SHARED_307);
    return SHARED_307;
}
static int scene_ready(int index,ScenePart part){
    return index>=0 && scene_inputs[index] && part.offset<=scene_sizes[index] &&
        part.size<=scene_sizes[index]-part.offset;
}
static int engine_index(uint64_t name,int wide) {
    for(unsigned i=0;i<ENGINE_COUNT;i++){
        const char *path=engine_files[i].path;
        if(match_path(name,path,wide) || match_path(name,path+9,wide)) return (int)i;
    }
    return -1;
}
static int metadata_path(uint64_t name,int wide) {
    return match_path(name,"c:\\games\\oriwotw_data\\il2cpp_data\\metadata\\global-metadata.dat",wide) ||
           match_path(name,"oriwotw_data\\il2cpp_data\\metadata\\global-metadata.dat",wide);
}
unsigned metadata_views,metadata_bytes;
static unsigned live_view;
enum { MAPPING_HANDLE=0x2501 };
static unsigned mapping_size;
static int settings_path(uint64_t name,int wide) {
    return match_path(name,"c:\\games\\oriwotw_data\\globalgamemanagers",wide) ||
           match_path(name,"oriwotw_data\\globalgamemanagers",wide);
}
static int config_path(uint64_t name,int wide) {
    return match_path(name,"c:\\games\\oriwotw_data\\boot.config",wide) ||
           match_path(name,"oriwotw_data\\boot.config",wide);
}
static int info_path(uint64_t name,int wide) {
    return match_path(name,"c:\\games\\oriwotw_data\\app.info",wide) ||
           match_path(name,"oriwotw_data\\app.info",wide);
}
void I_ole32_dll_CoTaskMemAlloc(CPU *c) { RET(allocate(c,A0)); }
void I_ole32_dll_CoTaskMemFree(CPU *c) { I_kernel32_dll_LocalFree(c); }
void I_shell32_dll_SHGetFolderPathW(CPU *c) {
    uint64_t dest=AN(4);
    if(!dest) { RET(0x80070057u); return; }
    wr16(dest,0);
    if(A2 || A3>1) { RET(0x80070057u); return; }
    const uint16_t *path=NULL;
    switch(A1&0xff) {
        case 5: path=u"C:\\Users\\Player\\Documents"; break;
        case 26: path=u"C:\\Users\\Player\\AppData\\Roaming"; break;
        case 28: path=u"C:\\Users\\Player\\AppData\\Local"; break;
        case 40: path=u"C:\\Users\\Player"; break;
        default: boot_stop(BAD_STATE,"guest folder",c->fn,A1);
    }
    for(unsigned i=0;;i++) { wr16(dest+2*i,path[i]); if(!path[i]) break; }
    RET(0);
}
static const char *const roots[]={
    "c:\\windows","c:\\windows\\system32","c:\\windows\\fonts",
    "c:\\","c:\\games","c:\\users","c:\\users\\player","c:\\users\\player\\documents",
    "c:\\users\\player\\appdata","c:\\users\\player\\appdata\\roaming",
    "c:\\users\\player\\appdata\\local","c:\\users\\player\\appdata\\locallow",
    "c:\\users\\player\\appdata\\local\\temp","c:\\users\\player\\appdata\\local\\temp\\"
};
static void path_output(CPU *c,const char *path,int wide,uint64_t dest,unsigned count) {
    unsigned n=0;
    while(path[n]) n++;
    if(count<=n) { RET(n+1); return; }
    if(!dest) { guest_local.last_error=87; RET(0); return; }
    if(wide) for(unsigned i=0;i<=n;i++) wr16(dest+2*i,path[i]);
    else memcpy(PTR(dest),path,n+1);
    RET(n);
}
static void path_result(CPU *c,const char *path,int wide) {
    path_output(c,path,wide,A1,(unsigned)A0);
}
// Only expose names in the guest's virtual filesystem.
K(GetWindowsDirectoryW) { path_output(c,"C:\\Windows",1,A0,(unsigned)A1); }
K(GetSystemDirectoryA) { path_output(c,"C:\\Windows\\System32",0,A0,(unsigned)A1); }
K(GetSystemDirectoryW) { path_output(c,"C:\\Windows\\System32",1,A0,(unsigned)A1); }
K(GetWindowsDirectoryA) { path_output(c,"C:\\Windows",0,A0,(unsigned)A1); }
K(GetTempPathW) { path_result(c,"C:\\Users\\Player\\AppData\\Local\\Temp\\",1); }
K(GetCurrentDirectoryW) { path_result(c,"C:\\Games",1); }
K(GetCurrentDirectoryA) { path_result(c,"C:\\Games",0); }
// Guest DLL lookup only understands the virtual game tree and the compiled
// module table. A search path must never be passed to Android's dlopen.
static char dll_directory[260];
static unsigned dll_search_mode;
K(SetDllDirectoryW) {
    if(!A0 || !rd16(A0)){
        dll_search_mode=A0?1:0;
        dll_directory[0]=0;
        RET(1);return;
    }
    char temp[260];
    unsigned n=0;
    for(;n<sizeof temp;n++){
        unsigned ch=rd16(A0+2*n);
        if(ch<32 && ch){guest_local.last_error=87;RET(0);return;}
        if(ch>126){guest_local.last_error=3;RET(0);return;}
        temp[n]=ch=='/'?'\\':ch;
        if(!ch)break;
    }
    if(n==sizeof temp){guest_local.last_error=206;RET(0);return;}
    while(n && temp[n-1]=='\\')temp[--n]=0;
    if(!match_path(G(temp),"c:\\games",0) &&
       !match_path(G(temp),"c:\\games\\oriwotw_data",0) &&
       !match_path(G(temp),"c:\\games\\oriwotw_data\\plugins",0) &&
       !match_path(G(temp),"c:\\games\\oriwotw_data\\plugins\\x86_64",0)){
        guest_local.last_error=3;RET(0);return;
    }
    memcpy(dll_directory,temp,n+1);
    dll_search_mode=2;
    RET(1);
}
K(GetDllDirectoryW){
    if(dll_search_mode!=2){if(A0 && A1)wr16(A1,0);RET(0);return;}
    path_result(c,dll_directory,1);
}
static char dirs[24][260];
static unsigned dir_count;
static int root_path(uint64_t name,int wide) {
    if(match_path(name,"c:\\games\\oriwotw_data\\output",wide) ||
       match_path(name,"c:\\games\\oriwotw_data\\plugins",wide) ||
       match_path(name,"c:\\games\\oriwotw_data\\streamingassets",wide) ||
       match_path(name,"c:\\games\\oriwotw_data\\resources",wide)) return 1;
    for(unsigned i=0;i<sizeof roots/sizeof roots[0];i++)
        if(match_path(name,roots[i],wide)) return 1;
    for(unsigned i=0;i<dir_count;i++) if(match_path(name,dirs[i],wide)) return 1;
    return 0;
}
// Canonicalize plain ASCII descendants of the in-memory profile. Reject
// traversal, device names with a colon and alternate streams.
static int profile_path(uint64_t name,int wide,char *out) {
    const char prefix[]="c:\\users\\player\\";
    const char games[]="c:\\games\\";
    static const char *const folders[]={
        "c:\\games\\ori and the will of the wisps",
        "c:\\games\\ori and the will of the wisps trial",
        "c:\\games\\oriwotw_data\\output\\ghosts"
    };
    int player=1,game=1;
    if(!name) return 0;
    unsigned begin=0;
    for(unsigned i=0;i<260;i++) {
        unsigned ch=wide?rd16(name+2*i):rd8(name+i);
        if(ch=='/') ch='\\';
        if(ch>='A' && ch<='Z') ch+='a'-'A';
        if(i<sizeof prefix-1 && ch!=prefix[i])player=0;
        if(i<sizeof games-1 && ch!=games[i])game=0;
        if(!player && !game)return 0;
        if(i<(player?sizeof prefix:sizeof games)-1){
            if(!ch)return 0;
        } else if(!ch || ch=='\\') {
            if(i==begin || out[i-1]=='.' || out[i-1]==' ') return 0;
        } else if(ch<32 || ch>=127 || ch==':' || ch=='?' || ch=='*' ||
                  ch=='|' || ch=='"' || ch=='<' || ch=='>') return 0;
        out[i]=ch;
        if(ch=='\\') begin=i+1;
        if(!ch){
            if(player)return begin;
            // Profile and replay directories are private to this guest.
            // Nothing in this namespace is ever opened on the host.
            for(unsigned j=0;j<sizeof folders/sizeof *folders;j++){
                unsigned k=0;
                while(folders[j][k] && out[k]==folders[j][k])k++;
                if(!folders[j][k] && (!out[k] || out[k]=='\\'))return begin;
            }
            return 0;
        }
    }
    return 0;
}
// Normalize redundant separators on local drive directories only. Do not
// resolve dot components or expose a real host path to the guest.
static int directory_path(uint64_t name,int wide,char *out){
    if(!name)return 0;
    unsigned n=0;
    for(unsigned i=0;i<260;i++){
        unsigned ch=wide?rd16(name+2*i):rd8(name+i);
        if(!ch){
            if(n<3 || out[0]!='c' || out[1]!=':' || out[2]!='\\')return 0;
            if(n>3 && out[n-1]=='\\')n--;
            out[n]=0;
            return 1;
        }
        if(ch>=127 || ch<32)return 0;
        if(ch=='/')ch='\\';
        if(ch>='A' && ch<='Z')ch+='a'-'A';
        if(ch=='\\' && n>=3 && out[n-1]=='\\')continue;
        out[n++]=ch;
    }
    return 0;
}
static int directory_exists(uint64_t name,int wide){
    char clean[260];
    if(!directory_path(name,wide,clean))return 0;
    return root_path(G(clean),0) || match_path(G(clean),"c:\\games",0) ||
        match_path(G(clean),"c:\\games\\oriwotw_data",0);
}
static int session_exists(uint64_t name);
static void profile_changed(CPU *c){
    profile_dirty=1;
    if(!profile_commit()){guest_local.last_error=112;RET(0);return;}
    RET(1);
}
K(CreateDirectoryW) {
    char path[260]={0},clean[260];
    if(directory_exists(A0,1) || session_exists(A0)) { guest_local.last_error=183; RET(0); return; }
    int begin=directory_path(A0,1,clean)?profile_path(G(clean),0,path):0;
    if(!begin) {
        if(host_lookup)host_lookup("denied-dir",A0,1);
        guest_local.last_error=5; RET(0); return;
    }
    path[begin-1]=0;
    if(!root_path(G(path),0)) { guest_local.last_error=3; RET(0); return; }
    if(dir_count==24) { guest_local.last_error=8; RET(0); return; }
    path[begin-1]='\\';
    unsigned dirty=profile_dirty;
    memcpy(dirs[dir_count++],path,sizeof path);
    profile_changed(c);
    if(!c->rax){ memset(dirs[--dir_count],0,260);profile_dirty=dirty; }
}
// Diagnostic stream with an independent lifetime from volatile profile files.
uint8_t engine_log[256*1024];
unsigned log_size,log_live,log_handles;
static int log_path(uint64_t name,int wide) {
    return match_path(name,"c:\\users\\player\\appdata\\local\\moon studios\\oriandthewillofthewisps\\output_log.txt",wide);
}
typedef struct {
    unsigned live;
    uint64_t pos;
    const uint8_t *data;
    unsigned size;
    unsigned *read_bytes;
    unsigned writable,reading,sharing;
    struct SessionFile *session;
} ConfigFile;
enum { CONFIG_BASE=0x6000, FILE_LIMIT=512 };
static ConfigFile handles[FILE_LIMIT];
static ConfigFile *file_index[FILE_LIMIT];
// A duplicated handle shares its seek position and lifetime with the original.
static unsigned bind_file(ConfigFile *f) {
    for(unsigned i=0;i<FILE_LIMIT;i++) if(!file_index[i]) {
        file_index[i]=f;
        f->live++;
        return i+CONFIG_BASE;
    }
    return 0;
}

#include "session_files.h"
static ConfigFile *opened(uint64_t h) {
    ConfigFile *f=h-CONFIG_BASE<FILE_LIMIT?file_index[h-CONFIG_BASE]:NULL;
    if(f && f->data==engine_log) f->size=log_size;
    if(f && f->session)f->size=f->session->size;
    return f;
}
static int session_exists(uint64_t name){return !!session_lookup(name,1);}
static int profile_child(const char *name,const char *parent){
    if(!name[0])return 0;
    unsigned i=0;
    while(parent[i] && name[i]==parent[i])i++;
    return !parent[i] && name[i]=='\\';
}
// Virtual folders only. Never recurse, unlink files or touch host paths.
K(RemoveDirectoryW){
    char path[260];
    if(!directory_path(A0,1,path)){guest_local.last_error=3;RET(0);return;}
    unsigned index=0;
    while(index<dir_count && !match_path(G(path),dirs[index],0))index++;
    if(index==dir_count){
        guest_local.last_error=directory_exists(A0,1)?5:session_exists(A0)?267:3;
        RET(0);return;
    }
    for(unsigned i=0;i<dir_count;i++)if(profile_child(dirs[i],path)){
        guest_local.last_error=145;RET(0);return;
    }
    for(unsigned i=0;i<TEMP_COUNT;i++)
        if(profile_child(temporary[i].name,path) || (editing[i] && profile_child(prior[i].name,path))){
            guest_local.last_error=145;RET(0);return;
        }
    unsigned dirty=profile_dirty;
    char saved[260];
    memcpy(saved,dirs[index],260);
    if(index+1<dir_count)memmove(dirs[index],dirs[index+1],(dir_count-index-1)*260);
    memset(dirs[--dir_count],0,260);
    profile_changed(c);
    if(!c->rax){
        if(index<dir_count)memmove(dirs[index+1],dirs[index],(dir_count-index)*260);
        memcpy(dirs[index],saved,260);
        dir_count++;
        profile_dirty=dirty;
    }
}
K(DeleteFileW) {
    if(!log_path(A0,1)) {
        SessionFile *entry=session_lookup(A0,1);
        if(!entry){guest_local.last_error=2;RET(0);return;}
        if(entry->attributes&1){guest_local.last_error=5;RET(0);return;}
        if(session_busy(entry)){guest_local.last_error=32;RET(0);return;}
        unsigned dirty=profile_dirty;
        char first=entry->name[0];
        entry->name[0]=0;
        profile_changed(c);
        if(!c->rax){entry->name[0]=first;profile_dirty=dirty;}
        return;
    }
    if(!log_live || log_handles) { guest_local.last_error=log_handles?32:2; RET(0); return; }
    log_live=0; log_size=0; RET(1);
}
extern void host_lookup(const char*,uint64_t,int) __attribute__((weak));
// Repeated lookups on a descending stack can exhaust Android's native
// thread stack before Unity gets a chance to report an absent resource.
static void check_recursion(CPU *c,int index){
    static struct { uint64_t stack,top,host; unsigned failures; } misses[SCENE_COUNT];
    if(index<0 || scene_inputs[index])return;
    uint64_t host=(uintptr_t)__builtin_frame_address(0);
    typeof(*misses) *m=&misses[index];
    if(m->stack!=c->stack_hi || host>=m->host || c->rsp>=m->top){
        m->stack=c->stack_hi;m->top=c->rsp;m->host=host;m->failures=0;
    }
    if(++m->failures>=64 && host+65536<m->host && c->rsp+4096<m->top)
        boot_stop(BAD_STATE,"recursive missing resource",c->fn,index);
}
static unsigned attributes(CPU *c,uint64_t name,int wide,uint64_t out) {
    for(unsigned i=0;name && i<sizeof(last_lookup)-1;i++) {
        unsigned ch=wide?rd16(name+i*2):rd8(name+i);
        last_lookup[i]=ch<128?ch:'?';
        if(!ch) break;
    }
    if(host_lookup) host_lookup("stat",name,wide);
    unsigned flags,size;
    SessionFile *temp=session_lookup(name,wide);
    uint64_t modified=0;
    int idx=engine_index(name,wide);
    ScenePart part={0};
    int scene=scene_index(name,wide,&part);
    check_recursion(c,scene);
    if(scene_ready(scene,part)){
        flags=0x21;size=part.size;modified=SETTINGS_TIME;
    } else if(idx>=0 && engine_inputs[idx]) {
        flags=0x21; size=engine_files[idx].size;modified=engine_files[idx].mtime;
    } else if(settings_path(name,wide)) {
        flags=0x21; size=SETTINGS_SIZE; modified=SETTINGS_TIME;
        settings_queries++;
    } else if(metadata_path(name,wide)) {
        flags=0x21; size=METADATA_SIZE; modified=METADATA_TIME;
    } else if(match_path(name,"c:\\games\\oriwotw_data\\il2cpp_data",wide) ||
              match_path(name,"c:\\games\\oriwotw_data\\il2cpp_data\\metadata",wide)) {
        flags=0x10; size=0;
    } else if(config_path(name,wide)) {
        flags=0x21; size=sizeof boot_config; modified=CONFIG_TIME;
    } else if(info_path(name,wide)) {
        flags=0x21; size=sizeof app_info; modified=APP_TIME;
    } else if(temp) {
        flags=temp->attributes;size=temp->size;modified=state.host.filetime;
    } else if(log_live && log_path(name,wide)) {
        flags=0x20; size=log_size;
    } else if(directory_exists(name,wide) || root_path(name,wide) || match_path(name,"c:\\games",wide) || match_path(name,"c:\\games\\oriwotw_data",wide)
              || match_path(name,"oriwotw_data",wide)) {
        flags=0x10; size=0;
    } else if(match_path(name,"c:\\games\\oriwotw.exe",wide)) {
        flags=0x21; size=IMAGE_BYTES;
    } else if(match_path(name,"c:\\games\\unityplayer.dll",wide)) {
        flags=0x21; size=UNITY_FILE_SIZE;
    } else {
        guest_local.last_error=name?2:87;
        return 0xffffffffu;
    }
    if(out) {
        memset(PTR(out),0,36);
        wr32(out,flags);
        wr64(out+20,modified);
        wr32(out+32,size);
    }
    return flags;
}
K(GetFileAttributesExW) {
    if(A1 || !A2) { guest_local.last_error=87; RET(0); return; }
    RET(attributes(c,A0,1,A2)!=0xffffffffu);
}
// This namespace has no generated 8.3 aliases. Existing names are already long.
K(GetLongPathNameW){
    if(!A0 || (!A1 && (uint32_t)A2)){guest_local.last_error=87;RET(0);return;}
    if(attributes(c,A0,1,0)==0xffffffffu){RET(0);return;}
    unsigned n=0;
    while(n<260 && rd16(A0+2*n))n++;
    if(n==260){guest_local.last_error=206;RET(0);return;}
    if((uint32_t)A2<=n){RET(n+1);return;}
    memmove(PTR(A1),PTR(A0),2*(n+1));
    RET(n);
}
K(GetFileAttributesW) { RET(attributes(c,A0,1,0)); }
K(GetFileAttributesA) { RET(attributes(c,A0,0,0)); }
void I_shlwapi_dll_PathFileExistsW(CPU *c) { RET(attributes(c,A0,1,0)!=0xffffffffu); }

static void open_input(CPU *c,int wide) {
    if(host_lookup) host_lookup("open",A0,wide);
    unsigned free_id=0;
    while(free_id<FILE_LIMIT && file_index[free_id]) free_id++;
    if(free_id==FILE_LIMIT) {guest_local.last_error=4; RET(UINT64_MAX); return;}
    if(log_path(A0,wide)) {
        unsigned how=AN(4), existing=log_live;
        if(how<1 || how>5 || (AN(5)&0x04000000u)) { guest_local.last_error=87; RET(UINT64_MAX); return; }
        if(!existing && (how==3 || how==5)) { guest_local.last_error=2; RET(UINT64_MAX); return; }
        if(existing && how==1) { guest_local.last_error=80; RET(UINT64_MAX); return; }
        unsigned writing=!!(A1&0x50000006u),reading=!!(A1&0x90000001u);
        unsigned share=(unsigned)A2&7;
        // stdout and stderr open the same log with separate file pointers.
        // Honor both the existing handles' grants and the requested share flags.
        for(unsigned j=0;j<FILE_LIMIT;j++) {
            ConfigFile *other=&handles[j];
            if(!other->live || other->data!=engine_log) continue;
            if((writing && !(other->sharing&2)) || (reading && !(other->sharing&1)) ||
               (other->writable && !(share&2)) || (other->reading && !(share&1))) {
                guest_local.last_error=32; RET(UINT64_MAX);return;
            }
        }
        if(how==5 && !writing) { guest_local.last_error=5; RET(UINT64_MAX); return; }
        for(unsigned i=0;i<FILE_LIMIT;i++) if(!handles[i].live) {
            if(!existing || how==2 || how==5) log_size=0;
            log_live=1; log_handles++;
            handles[i]=(ConfigFile){0,0,engine_log,log_size,NULL,writing,reading,share};
            guest_local.last_error=existing && (how==2 || how==4)?183:0;
            RET(bind_file(&handles[i])); return;
        }
        guest_local.last_error=4; RET(UINT64_MAX); return;
    }
    char pending[260]={0};
    if(session_path(A0,wide,pending)){
        session_open(c,pending);
        if(host_lookup && c->rax==UINT64_MAX && guest_local.last_error==5)host_lookup("denied-file",A0,wide);
        return;
    }
    int settings=settings_path(A0,wide);
    if(settings && !settings_input)
        boot_stop(BAD_STATE,"globalgamemanagers input required",c->fn,SETTINGS_SIZE);
    ScenePart part={0};
    int idx=engine_index(A0,wide),scene=scene_index(A0,wide,&part);
    if(scene>=0 && !scene_ready(scene,part)){guest_local.last_error=2;RET(UINT64_MAX);return;}
    if(idx>=0 && !engine_inputs[idx]) {guest_local.last_error=2;RET(UINT64_MAX);return;}
    int app=info_path(A0,wide);
    int meta=metadata_path(A0,wide);
    if(idx<0 && scene<0 && !app && !meta && !settings && !config_path(A0,wide)) { guest_local.last_error=2; RET(UINT64_MAX); return; }
    if((A1&0x500d0116u) || (uint32_t)AN(4)!=3 || (AN(5)&0x04000000u)) {
        if(host_lookup)host_lookup("readonly",A0,wide);
        guest_local.last_error=5; RET(UINT64_MAX); return;
    }
    for(unsigned i=0;i<FILE_LIMIT;i++) if(!handles[i].live) {
        if(scene>=0) handles[i]=(ConfigFile){0,0,scene_inputs[scene]+part.offset,part.size,&scene_read[scene]};
        else if(idx>=0) handles[i]=(ConfigFile){0,0,engine_inputs[idx],engine_files[idx].size,&engine_read[idx]};
        else if(meta) handles[i]=(ConfigFile){0,0,PTR(METADATA_BASE),METADATA_SIZE,&metadata_bytes};
        else if(settings) handles[i]=(ConfigFile){0,0,settings_input,SETTINGS_SIZE,&settings_bytes};
        else if(app) handles[i]=(ConfigFile){0,0,app_info,sizeof app_info,&info_bytes};
        else {
            handles[i]=(ConfigFile){0,0,boot_config,sizeof boot_config,&config_bytes};
            config_opens++;
        }
        RET(bind_file(&handles[i])); return;
    }
    guest_local.last_error=4; RET(UINT64_MAX);
}
K(CreateFileW) { open_input(c,1); }
K(CreateFileA) { open_input(c,0); }
K(GetFileType) {
    if(pipe_type(A0)) {RET(3);return;}
    if(opened(A0)) { RET(1); return; }
    guest_local.last_error=6; RET(0);
}
K(GetFileSize) {
    if(!opened(A0)) { guest_local.last_error=6; RET(0xffffffffu); return; }
    if(A1) wr32(A1,0);
    RET(opened(A0)->size);
}
K(GetFileSizeEx) {
    ConfigFile *f=opened(A0);
    if(!f || !A1) { guest_local.last_error=f?87:6; RET(0); return; }
    wr64(A1,f->size); RET(1);
}
K(GetFileInformationByHandleEx) {
    ConfigFile *f=opened(A0);
    if(!f || A1!=1 || !A2 || (unsigned)A3<24) { guest_local.last_error=f?87:6; RET(0); return; }
    memset(PTR(A2),0,24);
    wr64(A2,(f->size+4095ull)&~4095ull);
    wr64(A2+8,f->size); wr32(A2+16,1);
    RET(1);
}
K(CreateFileMappingW) {
    ConfigFile *f=opened(A0);
    uint64_t n=((uint64_t)(uint32_t)A3<<32)|(uint32_t)AN(4);
    if(!f || f->data!=PTR(METADATA_BASE)) { guest_local.last_error=6; RET(0); return; }
    if((uint32_t)A2!=2 || AN(5) || n>f->size || mapping_size) {
        boot_stop(BAD_STATE,"metadata mapping mode",c->fn,A2);
    }
    mapping_size=n?n:f->size;
    guest_local.last_error=0; RET(MAPPING_HANDLE);
}
K(MapViewOfFile) {
    if(A0!=MAPPING_HANDLE || !mapping_size) { guest_local.last_error=6; RET(0); return; }
    if((uint32_t)A1!=4 || (uint32_t)A2 || (uint32_t)A3 || AN(4)>mapping_size || live_view)
        boot_stop(BAD_STATE,"metadata view mode",c->fn,A1);
    live_view=AN(4)?AN(4):mapping_size;
    metadata_views++;
    RET(METADATA_BASE);
}
K(UnmapViewOfFile) {
    if(A0!=METADATA_BASE || !live_view) { guest_local.last_error=487; RET(0); return; }
    live_view=0; RET(1);
}
extern void scene_consumed(unsigned,const unsigned char *,unsigned) __attribute__((weak));
K(ReadFile) {
    if(pipe_type(A0)==PIPE_INPUT && A3 && !AN(4)) {wr32(A3,0); RET(1); return;}
    ConfigFile *f=opened(A0);
    if(A3) wr32(A3,0);
    if(!f) { guest_local.last_error=6; RET(0); return; }
    if(!A3 || AN(4) || (!A1 && (unsigned)A2)) { guest_local.last_error=87; RET(0); return; }
    if((f->data==engine_log || f->session) && !f->reading) {guest_local.last_error=5;RET(0);return;}
    unsigned n=f->pos<f->size?f->size-f->pos:0;
    if(n>(unsigned)A2) n=(unsigned)A2;
    if(n){
        const unsigned char *start=f->data+f->pos;
        unsigned scene=SCENE_COUNT;
        if(f->read_bytes){
            for(unsigned i=0;i<SCENE_COUNT;i++)if(f->read_bytes==&scene_read[i]){
                scene=i;
                break;
            }
        }
#ifdef ORI_LOGIC_TRIAL
        uint64_t begin=f->read_bytes && ori_track_io?ori_stage_start():0;
        if(ori_async_scene && scene<SCENE_COUNT && !f->session && !f->writable)
            ori_scene_copy(PTR(A1),start,n,f->size-f->pos-n);
        else
#endif
            memcpy(PTR(A1),start,n);
#ifdef ORI_LOGIC_TRIAL
        if(f->read_bytes)ori_read_end(begin,(uintptr_t)(start+n),f->size-f->pos-n,n);
#endif
        // Packed ranges have their own logical sizes. Only the mapping knows
        // whether it is large enough for page eviction.
        if(scene_consumed && scene<SCENE_COUNT)scene_consumed(scene,start,n);
    }
    f->pos+=n;
    if(f->read_bytes){ *f->read_bytes+=n;scene_total_read+=n; }
    wr32(A3,n); RET(1);
}
K(WriteFile) {
    if((pipe_type(A0)==PIPE_OUTPUT || pipe_type(A0)==PIPE_ERROR) && A3 && !AN(4) && (A1 || !(unsigned)A2)) {
        unsigned n=(unsigned)A2, keep=n<sizeof console_tail?n:sizeof console_tail;
        unsigned old=console_length<sizeof console_tail-keep?console_length:sizeof console_tail-keep;
        memmove(console_tail,console_tail+console_length-old,old);
        if(keep) memcpy(console_tail+old,PTR(A1+n-keep),keep);
        console_length=old+keep;wr32(A3,n);RET(1);return;
    }
    ConfigFile *f=opened(A0);
    if(A3) wr32(A3,0);
    if(!f || !f->writable || (!f->session && f->data!=engine_log)) { guest_local.last_error=f?5:6; RET(0); return; }
    unsigned n=A2;
    if(AN(4) || !A3 || (!A1 && n)) { guest_local.last_error=87; RET(0); return; }
    if(!n) { RET(1); return; }
    if(f->session){
        if(f->pos>TEMP_BYTES || n>TEMP_BYTES-f->pos){session_reject_replace(f->session);guest_local.last_error=112;RET(0);return;}
        session_edit(f->session);
        if(f->pos>f->size)memset(f->session->data+f->size,0,f->pos-f->size);
        memmove(f->session->data+f->pos,PTR(A1),n);
        f->pos+=n;
        if(f->pos>f->size)f->session->size=f->size=f->pos;
        wr32(A3,n);RET(1);return;
    }
    if(f->pos>sizeof engine_log || n>sizeof engine_log-f->pos) { guest_local.last_error=112; RET(0); return; }
    if(f->pos>log_size) memset(engine_log+log_size,0,f->pos-log_size);
    memmove(engine_log+f->pos,PTR(A1),n);
    extern void engine_categories(const uint8_t*,unsigned) __attribute__((weak));
    if(engine_categories)engine_categories(engine_log+f->pos,n);
    f->pos+=n;
    if(f->pos>log_size) log_size=f->size=f->pos;
    wr32(A3,n); RET(1);
}
K(FlushFileBuffers) {
    if(pipe_type(A0)==PIPE_OUTPUT || pipe_type(A0)==PIPE_ERROR) {RET(1);return;}
    ConfigFile *f=opened(A0);
    if(!f || !f->writable) { guest_local.last_error=f?5:6; RET(0); return; }
    if(f->session && !session_flush(f->session,0)){guest_local.last_error=112;RET(0);return;}
    RET(1);
}
static void seek_input(CPU *c,int extended) {
    ConfigFile *f=opened(A0);
    uint32_t failed=extended?0:0xffffffffu;
    if(!f || (unsigned)A3>2) { guest_local.last_error=f?87:6; RET(failed); return; }
    int64_t delta=extended?(int64_t)A1:A2?(int64_t)(((uint64_t)rd32(A2)<<32)|(uint32_t)A1):(int32_t)A1;
    int64_t base=A3==0?0:A3==1?f->pos:f->size;
    if(delta < -base || delta>INT64_MAX-base || (!extended && !A2 && base+delta>UINT32_MAX)) {
        guest_local.last_error=delta<0?131:87; RET(failed); return;
    }
    f->pos=base+delta;
    if(A2) {
        if(extended) wr64(A2,f->pos);
        else wr32(A2,f->pos>>32);
    }
    guest_local.last_error=0;
    RET(extended?1:(uint32_t)f->pos);
}
K(SetFilePointer) { seek_input(c,0); }
K(SetFilePointerEx) { seek_input(c,1); }

#include "session_search.h"
