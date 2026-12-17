#pragma once
// Private environment for this diagnostic. No host variables are inherited or modified.
enum { ENV_MAX=32768, ENV_COPIES=8 };
static uint16_t variables[ENV_MAX],snapshots[ENV_COPIES][ENV_MAX];
static unsigned taken[ENV_COPIES],used_chars;
static unsigned fold_env(unsigned ch) { return ch>='A' && ch<='Z'?ch+32:ch; }
static unsigned env_span(uint64_t p,int name) {
    unsigned i=0;
    if(!p) return 0;
    for(;i<ENV_MAX;i++) {
        unsigned ch=rd16(p+2*i);
        if(!ch) return i;
        if(name && (ch=='=' || ch>127)) return 0;
    }
    return ENV_MAX;
}
static unsigned env_index(uint64_t key,unsigned n,unsigned *end) {
    unsigned i=0;
    while(i<used_chars) {
        unsigned start=i,j=0;
        while(variables[i]) i++;
        i++;
        while(j<n && variables[start+j]!='=' &&
              fold_env(variables[start+j])==fold_env(rd16(key+2*j))) j++;
        if(j==n && variables[start+j]=='=') { *end=i; return start; }
    }
    *end=used_chars; return used_chars;
}
K(SetEnvironmentVariableW) {
    unsigned n=env_span(A0,1),v=env_span(A1,0),end;
    if(!n || n>=ENV_MAX) { guest_local.last_error=87; RET(0); return; }
    unsigned pos=env_index(A0,n,&end),count=A1?n+v+2:0;
    unsigned total=used_chars-(end-pos)+count;
    if(total>=ENV_MAX) { guest_local.last_error=8; RET(0); return; }
    memmove(variables+pos+count,variables+end,2*(used_chars-end+1));
    if(A1) {
        memcpy(variables+pos,PTR(A0),2*n);
        variables[pos+n]='=';
        memcpy(variables+pos+n+1,PTR(A1),2*(v+1));
    }
    used_chars=total;
    if(!total) variables[1]=0;
    RET(1);
}
K(GetEnvironmentVariableW) {
    unsigned n=env_span(A0,1),end;
    if(!n || n>=ENV_MAX) { guest_local.last_error=87; RET(0); return; }
    unsigned pos=env_index(A0,n,&end);
    if(pos==used_chars) { guest_local.last_error=203; RET(0); return; }
    unsigned size=end-pos-n-1;
    if((unsigned)A2<size) { RET(size); return; }
    if(!A1) { guest_local.last_error=87; RET(0); return; }
    memcpy(PTR(A1),variables+pos+n+1,size*2);
    if(size==1) guest_local.last_error=0;
    RET(size-1);
}
K(GetEnvironmentStringsW) {
    for(unsigned i=0;i<ENV_COPIES;i++) if(!taken[i]) {
        taken[i]=1;
        memcpy(snapshots[i],variables,2*(used_chars?used_chars+1:2));
        RET(G(snapshots[i])); return;
    }
    guest_local.last_error=8; RET(0);
}
K(FreeEnvironmentStringsW) {
    for(unsigned i=0;i<ENV_COPIES;i++) if(taken[i] && A0==G(snapshots[i])) {
        taken[i]=0; RET(1); return;
    }
    guest_local.last_error=87; RET(0);
}
