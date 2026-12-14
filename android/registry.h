#pragma once
// Private guest registry, persisted separately from all host keys.
#define REG(name) void I_advapi32_dll_##name(CPU *c)
enum { KEY_BASE=0x4600 };
typedef struct { uint32_t root,refs; uint16_t name[260]; } RegKey;
static RegKey guest_keys[32];
static int reg_key(uint64_t h) {
    if(h-KEY_BASE<32 && guest_keys[h-KEY_BASE].refs) return (int)(h-KEY_BASE);
    return -1;
}
static void reg_open(CPU *c,int create,int extended) {
    unsigned root=(unsigned)A0;
    uint64_t dst=create?(extended?AN(7):A2):AN(4);
    uint64_t disp=create && extended?AN(8):0;
    if(!dst) {RET(87);return;}
    wr64(dst,0);
    if(root-0x80000000u>5) {RET(6);return;}
    if(!A1 || !rd16(A1)) {wr64(dst,A0); RET(0);return;}
    uint16_t name[260]={0};
    for(unsigned i=0;i<260;i++) {
        uint16_t v=rd16(A1+2*i);
        if(!v) break;
        if(i==259) {RET(206);return;}
        name[i]=v>='A' && v<='Z'?v+32:v;
    }
    unsigned slot=32;
    for(unsigned i=0;i<32;i++) {
        RegKey *k=&guest_keys[i];
        if(!k->root && slot==32) slot=i;
        if(k->root!=root) continue;
        unsigned j=0;
        while(name[j] && k->name[j]==name[j]) j++;
        if(name[j]!=k->name[j]) continue;
        k->refs++; wr64(dst,KEY_BASE+i); if(disp) wr32(disp,2); RET(0);return;
    }
    if(!create) {RET(2);return;}
    if(root!=0x80000001u) {RET(5);return;}
    if(slot==32) {RET(8);return;}
    RegKey *k=&guest_keys[slot]; k->root=root; k->refs=1;
    profile_dirty=1;
    memcpy(k->name,name,sizeof name);
    wr64(dst,KEY_BASE+slot); if(disp) wr32(disp,1); RET(0);
}
REG(RegOpenKeyExW) {reg_open(c,0,1);}
REG(RegCreateKeyExW) {reg_open(c,1,1);}
REG(RegCreateKeyW) {reg_open(c,1,0);}
REG(RegCloseKey) {
    int k=reg_key(A0);
    if(k>=0) {guest_keys[k].refs--;RET(profile_commit()?0:112);return;}
    RET((unsigned)A0-0x80000000u<=5?0:6);
}
// Only HKCU preferences can be written. Match A/W names using CP1252.
typedef struct {
    uint32_t key,type,size;
    uint16_t name[260];
    uint8_t bytes[8192];
} RegValue;
static RegValue values[256];
static uint32_t reg_value(CPU *c,int wide,int writing) {
    int key=reg_key(A0);
    if(key<0) return 6;
    if(A2) return 87;
    uint16_t name[260]={0};
    if(A1) for(unsigned i=0;i<260;i++){
        uint16_t v=wide?rd16(A1+2*i):western[rd8(A1+i)].ch;
        if(!v) break;
        if(i==259) return 206;
        name[i]=(v>='A' && v<='Z')?v+32:v;
    }
    RegValue *entry=NULL,*available=NULL;
    for(unsigned i=0;i<256;i++){
        RegValue *r=values+i;
        if(!r->key && !available) available=r;
        if(r->key!=(unsigned)key+1) continue;
        unsigned j=0;
        while(name[j] && name[j]==r->name[j]) j++;
        if(name[j]==r->name[j]) {entry=r;break;}
    }
    uint64_t buf=AN(4),count=AN(5);
    if(writing){
        unsigned n=(uint32_t)count;
        if(n && !buf) return 87;
        int text=A3==1 || A3==2 || A3==7;
        if(n>8192 || (text && !wide && n>4096)) return 8;
        if(!entry) entry=available;
        if(!entry) return 8;
        entry->key=key+1;entry->type=(unsigned)A3;
        memcpy(entry->name,name,sizeof name);
        if(text && !wide) {
            for(unsigned i=0;i<n;i++) wr16(G(entry->bytes)+2*i,western[rd8(buf+i)].ch);
            n*=2;
        } else if(n) memcpy(entry->bytes,PTR(buf),n);
        entry->size=n;
        profile_dirty=1;
        return 0;
    }
    if(!entry) return 2;
    if(buf && !count) return 87;
    if(A3) wr32(A3,entry->type);
    unsigned ansi=!wide && (entry->type==1 || entry->type==2 || entry->type==7);
    unsigned need=ansi?entry->size/2:entry->size;
    unsigned cap=buf?rd32(count):0;
    if(count) wr32(count,need);
    if(!buf) return 0;
    if(cap<need) return 234;
    if(!ansi) memcpy(PTR(buf),entry->bytes,need);
    else for(unsigned i=0;i<need;i++){
        uint16_t ch=rd16(G(entry->bytes)+2*i);
        unsigned j=0;
        while(j<256 && western[j].ch!=ch) j++;
        wr8(buf+i,j<256?j:'?');
    }
    return 0;
}
REG(RegQueryValueExA) {RET(reg_value(c,0,0));}
REG(RegQueryValueExW) {RET(reg_value(c,1,0));}
REG(RegSetValueExA) {RET(reg_value(c,0,1));}
REG(RegSetValueExW) {RET(reg_value(c,1,1));}
