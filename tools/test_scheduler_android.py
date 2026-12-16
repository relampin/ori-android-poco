"""Run actual scheduler modes, memory checks and translated unit 330 loop on scratch buffers."""
import argparse
import json
import subprocess
from boot import CC,OUT,SRC
from mobile_jobs import modified
from poco_native_jobs import execute

FIXTURE = r"""
#ifdef NDEBUG
#error Requires assertions
#endif
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define ORI_NATIVE_JOBS
#define ORI_BC7_THREADS
#include "managed/mobile_bc7.c"
#include "managed/scheduler.c"
static unsigned worker;
unsigned current_guest_worker(void){return worker;}
void F_160768840(CPU *c){assert(0);}
static uint8_t arena[4<<20],other[4<<20],ref[4<<20];
static uint8_t *host_arena=arena,*offline_pages,*pages=other,modes[1024];
static size_t next_page=sizeof(other);
static struct { size_t used; } state={sizeof(arena)};
#define G(x) ((uintptr_t)(x))
@range@
static void loop(uintptr_t src,uintptr_t dst,unsigned n){
    uint64_t R_rax=src,R_rcx=dst,R_rdx=0,R_r8=n,cf=0,zf=0,of=0,sf=0,pr=0;
    XMM X_0;
    @loop@
    assert(!R_rdx && R_rax==src+n*16 && R_rcx==dst+n*16);
    assert(zf && !cf && !of && !sf && !pr);
    assert(!memcmp(&X_0,(void *)(R_rcx-16),16));
}
int main(void){
    memset(modes,4,sizeof modes);
    uint64_t a=G(arena),b=G(other);
    assert(!ori_guest_range(0,100,0) && !ori_guest_range(UINTPTR_MAX-4,16,1));
    assert(ori_guest_range(a+1,sizeof(arena)-1,1));
    assert(!ori_guest_range(a+sizeof(arena)-1,2,1));
    assert(!ori_guest_range(b+next_page-1,2,0));
    assert(!ori_guest_range(G(ref),10,0));
    modes[7]=2;
    assert(ori_guest_range(b,8*4096,0) && !ori_guest_range(b,8*4096,1));
    modes[7]=1;
    assert(!ori_guest_range(b,8*4096,0));
    modes[7]=4;
    assert(!setenv("ORI_NATIVE_JOBS","copy",1));
    ori_schedule_frame(120,299,120,0);
    assert(!ori_copy_mode);
    for(unsigned i=121;i<=360;i++)ori_schedule_frame(i,299,i,1);
    assert(ori_copy_mode==1 && !ori_copy_prefix(a,b,40000));
    for(unsigned i=361;i<=480;i++)ori_schedule_frame(i,299,i,1);
    assert(ori_copy_mode==2 && lanes>=2);
    assert(!ori_copy_prefix(a,b,32767) && !ori_copy_prefix(a,b,65536));
    assert(!ori_copy_prefix(a,a+16,32768) && !ori_copy_prefix(a+16,a,32768));
    assert(!ori_copy_prefix(a,G(ref),32768));
    worker=11;
    assert(!ori_copy_prefix(a,b,32768));
    worker=0;
    for(unsigned i=0;i<sizeof(arena);i++)arena[i]=(i*53u+(i>>8))&255;
    unsigned test[]={1,127,32767,32768,32769,49153,65535};
    for(unsigned i=0;i<sizeof(test)/sizeof(*test);i++){
        for(unsigned k=0;k<4;k++){
            unsigned s=(k&1)?1:0,d=(k&2)?3:0;
            memset(other,0x5a,sizeof other);
            memset(ref,0x5a,sizeof ref);
            memcpy(ref+d,arena+s,test[i]*16);
            loop(a+s,b+d,test[i]);
            assert(!memcmp(ref,other,sizeof ref));
        }
    }
    assert(stats.ran==16);
    unsigned sizes[]={1,3,4,15,16,17,127,512,65535};
    for(unsigned mode=3;mode<=5;++mode){
        ori_copy_mode=mode;
        ori_block_counts=(BlockCounts){0};
        for(unsigned i=0;i<sizeof(sizes)/sizeof(*sizes);++i){
            for(unsigned k=0;k<4;++k){
                unsigned s=(k&1)?1:0,d=(k&2)?3:0;
                memset(other,0x5a,sizeof other);
                memset(ref,0x5a,sizeof ref);
                memcpy(ref+d,arena+s,sizes[i]*16);
                loop(a+s,b+d,sizes[i]);
                assert(!memcmp(ref,other,sizeof ref));
            }
        }
        assert(ori_block_counts.ran==(mode!=3));
        assert(ori_block_counts.calls==(mode==5?0:36));
        assert(ori_block_counts.eligible==(mode==5?0:20));
        assert(ori_block_counts.large==ori_block_counts.eligible);
        assert(ori_block_counts.prefix==(mode==5?0:4*16*(16+17+127+512+65535-5)));
        worker=11;assert(!ori_copy_prefix(a,b,17));worker=0;
        assert(!ori_copy_prefix(a,a+255,16) && !ori_copy_prefix(a+255,a,16));
        assert(!ori_copy_prefix(a,G(ref),16) && !ori_copy_prefix(G(ref),a,16));
        assert(!ori_copy_prefix(UINTPTR_MAX-9,b,16));
        assert(!ori_copy_prefix(a,b,65536));
    }
    ori_copy_mode=2;
    unsigned copy_active=stats.max_active;
    for(unsigned i=481;i<=1200;i++)ori_schedule_frame(i,299,i,1);
    assert(!ori_copy_mode);
    ori_schedule_stop();
    for(unsigned i=1;i<=360;i++)ori_schedule_frame(i,299,i,1);
    assert(ori_copy_mode==2);
    ori_schedule_frame(361,298,361,1);
    assert(!ori_copy_mode);
    ori_schedule_stop();
    assert(!setenv("ORI_NATIVE_JOBS","textures",1));
    ori_schedule_frame(1,0,0,0);
    assert(!ori_copy_mode && ori_texture_lanes>=2);
    unsigned texture_lanes=ori_texture_lanes;
    // Full 2048 x 2048 output, independent from the mock guest reservations.
    unsigned char *pixels=malloc(1<<24),*serial=malloc(1<<24);
    assert(pixels && serial);
    Bc7Rows rows={arena,serial,512,2048,0,512};
    bc7_decode_rows(&rows);
    uint64_t stack[8]={0};
    stack[5]=G(pixels);
    CPU c={0};
    c.rsp=G(stack); c.rcx=512;c.rdx=512;c.r8=2048;c.r9=a;
    CPU expected=c;
    expected.rsp+=8;
    ori_bc7(&c);
    assert(!memcmp(&c,&expected,sizeof c) && !memcmp(serial,pixels,1<<24));
    assert(atomic_load(&ori_bc7_blocks)==262144);
    free(pixels);free(serial);
    ori_schedule_stop();
    printf("loop=28 local=108 parallel=16 max_active=%u texture_lanes=%u pixels=equal gates=ok\n",copy_active,texture_lanes);
}
"""


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--device",action="store_true")
    args=p.parse_args()
    original=(SRC/"boot.c").read_text(encoding="utf8")
    checks=original[original.index("int ori_guest_range("):]
    checks=checks[:checks.index("\n}")+2]
    code=modified().split("void F_1608c3ca0(CPU *c) {",1)[1]
    loop=code[:code.index("if (!zf) goto L_1608c4101;")+len("if (!zf) goto L_1608c4101;")]
    loop=loop[loop.index("    R_rdx = (uint32_t)((uint32_t)R_r8);\n    if (__builtin_expect(ori_copy_mode"):]
    source=FIXTURE.replace("@range@",checks).replace("@loop@",loop)
    binary=OUT/"boot/test-native-scheduler"
    subprocess.run([*CC,"-I",SRC,"-fno-strict-aliasing","-fwrapv","-ffp-contract=off",
                    SRC/"managed/native_jobs.c","-x","c","-","-llog","-o",binary],
                   input=source,text=True,check=True)
    if args.device:
        output,report,tag=execute(binary)
        if "pixels=equal gates=ok" not in output:raise ValueError(output)
        report["result"]=output
        dest=OUT/"managed/device-runs"/("native-check-"+tag+".json")
        dest.write_text(json.dumps(report,indent=2),encoding="utf8")
        print(dest)
        print(output)


if __name__=="__main__":main()
