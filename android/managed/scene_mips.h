#pragma once
// All offsets are relative to the validated metadata map. The .resS files stay read-only.
typedef struct {unsigned id,offset,original,mobile;} MipField;
static const MipField mip_fields[]={
#include "mip_selection.inc"
};
static int has_mips(unsigned id){
    for(unsigned i=0;i<sizeof(mip_fields)/sizeof(*mip_fields);i++)
        if(mip_fields[i].id==id)return 1;
    return 0;
}
static int select_mips(unsigned id,void *base,size_t bytes){
    // Validate every field before making any changes to this private mapping.
    unsigned touched=0;
    for(int pass=0;pass<2;pass++){
        for(unsigned i=0;i<sizeof(mip_fields)/sizeof(*mip_fields);i++){
            const MipField *p=&mip_fields[i];
            if(p->id!=id)continue;
            if(!base || p->offset>bytes || bytes-p->offset<4)return -1;
            unsigned char *field=(unsigned char*)base+p->offset;
            if(!pass){
                unsigned value;
                __builtin_memcpy(&value,field,4);
                if(value!=p->original)return -1;
            }else{
                __builtin_memcpy(field,&p->mobile,4);
                touched++;
            }
        }
    }
    return (int)touched;
}
