#pragma once
#include "locale_data.h"
// The guest's fixed Windows regional format follows the pt-BR development PC.
enum { DEFAULT_LCID=0x416 };
unsigned locale_requests;
static unsigned normalize_locale(unsigned value) {
    if(value==0 || value==0x400 || value==0x800) return DEFAULT_LCID;
    return value;
}
K(GetUserDefaultLCID) { locale_requests++; RET(DEFAULT_LCID); }
K(GetUserDefaultUILanguage) { locale_requests++; RET((uint16_t)DEFAULT_LCID); }
K(GetThreadLocale) { RET(DEFAULT_LCID); }
K(IsValidLocale) {
    unsigned id=normalize_locale(A0);
    RET(id==DEFAULT_LCID || id==0x409 || id==0x7f);
}
K(GetLocaleInfoW) {
    unsigned locale=normalize_locale(A0), kind=(unsigned)A1&0x3fffffffu;
    int capacity=(int)A3;
    if(capacity<0 || (!A2 && capacity)) { guest_local.last_error=87; RET(0); return; }
    for(unsigned i=0;i<sizeof locale_fields/sizeof locale_fields[0];i++) {
        if(locale_fields[i].locale!=locale || locale_fields[i].kind!=kind) continue;
        unsigned n=locale_fields[i].count;
        if(capacity && (unsigned)capacity<n) { guest_local.last_error=122; RET(0); return; }
        if(capacity) memcpy(PTR(A2),locale_text+locale_fields[i].offset,2*n);
        locale_requests++; RET(n); return;
    }
    guest_local.last_error=1004; RET(0);
}
K(EnumSystemLocalesW) {
    static const uint16_t names[][9]={u"00000416",u"00000409"};
    if(!A0 || A1>2) { guest_local.last_error=87; RET(0); return; }
    for(unsigned i=0;i<2;i++) {
        CPU nested=*c;
        nested.rsp=(nested.rsp-0x80)&~15ull;
        PUSH((&nested),0);
        nested.rcx=G(names[i]);
        call_ind_slow(&nested,A0);
        if(!(uint32_t)nested.rax) break;
    }
    RET(1);
}

