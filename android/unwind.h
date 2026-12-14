#pragma once
// Read-only walk of a translated x64 call stack. Handler execution and
// exception propagation are intentionally separate from diagnostic walks.
static void check_frame_memory(CPU *c,uint64_t addr,unsigned size) {
    if(addr<c->stack_lo || addr>c->stack_hi || size>c->stack_hi-addr)
        boot_stop(BAD_STATE,"unwind stack bounds",c->fn,addr);
}
K(RtlVirtualUnwind) {
    uint64_t base=A1,pc=A2,entry=A3,ctx=AN(4),handler=AN(5),frame=AN(6),ptrs=AN(7);
    uint64_t size=base==gimage_base?gimage_size:module && base==module->base?module->size:
                  base==gmod_gameassembly.base?gmod_gameassembly.size:0;
    if((unsigned)A0 || !ctx || !frame || pc-base>=size) boot_stop(BAD_STATE,"unwind mode",pc,A0);
    if(handler) wr64(handler,0);
    uint64_t sp=rd64(ctx+152);
    wr64(frame,sp);
    for(unsigned depth=0;depth<16;depth++) {
        if(entry-base>size-12) boot_stop(BAD_STATE,"unwind entry bounds",pc,entry);
        uint64_t info=base+rd32(entry+8);
        if(info-base>size-4 || (rd8(info)&7)!=1) boot_stop(BAD_STATE,"unwind format",pc,info);
        unsigned count=rd8(info+2),frame_reg=rd8(info+3)&15,scale=rd8(info+3)>>4;
        if(info-base+4+((count+1)&~1u)*2>size) boot_stop(BAD_STATE,"unwind codes",pc,count);
        uint64_t displacement=depth?UINT64_MAX:pc-base-rd32(entry);
        uint64_t origin=frame_reg?rd64(ctx+120+8*frame_reg)-16*scale:sp;
        if(!depth) wr64(frame,origin);
        for(unsigned i=0;i<count;) {
            uint64_t slot=info+4+2*i;
            unsigned op=rd8(slot+1)&15,r=rd8(slot+1)>>4;
            unsigned n=op==1?(r?3:2):(op==4 || op==8)?2:(op==5 || op==9)?3:1;
            if(i+n>count) boot_stop(BAD_STATE,"unwind length",pc,i);
            i+=n;
            if(rd8(slot)>displacement) continue;
            uint64_t amount=n==3?rd32(slot+2):n==2?rd16(slot+2):0;
            switch(op) {
                case 0:
                    check_frame_memory(c,sp,8);
                    wr64(ctx+120+8*r,rd64(sp));
                    if(ptrs) wr64(ptrs+128+8*r,sp);
                    sp+=8;break;
                case 1: sp+=r?amount:8*amount;break;
                case 2: sp+=8*r+8;break;
                case 3: sp=origin;break;
                case 4: case 5: case 8: case 9: {
                    unsigned len=op<8?8:16;
                    uint64_t address=origin+(n==2?len*amount:amount);
                    check_frame_memory(c,address,len);
                    memcpy(PTR(ctx+(op<8?120:416)+len*r),PTR(address),len);
                    if(ptrs) wr64(ptrs+(op<8?128:0)+8*r,address);
                    break;
                }
                default: boot_stop(BAD_STATE,"unwind opcode",pc,op);
            }
        }
        if(rd8(info)&32) {entry=info+4+((count+1)&~1u)*2;continue;}
        check_frame_memory(c,sp,8);
        wr64(ctx+248,rd64(sp));wr64(ctx+152,sp+8);RET(0);return;
    }
    boot_stop(BAD_STATE,"unwind chain",pc,entry);
}
