#pragma once
#include <stdint.h>

// One guest executor keeps all TLS and synchronization. Only a captured,
// scalar, void Draw may leave it. Never lend a guest stack to the consumer.
typedef struct {
    unsigned kind,slot;
    void *context;
    uint64_t args[6];
} DualDraw;
typedef uint32_t (*DualCall)(unsigned,unsigned,void *,const uint64_t *,void **);
typedef struct {
    uint64_t ticks,tail,bytes,max_bytes;
    unsigned switches,waits,locks,conditions,yields,signals,draws,eligible,copies;
} DualStats;

extern unsigned dual_mode;
extern DualStats dual_stats[2];
int dual_submit(const DualDraw *draw,DualCall call);
void dual_enter_main(void);
void dual_leave_main(void);
void dual_fence(void);
uint32_t dual_result(void);
void dual_frame(unsigned frame,int scene,unsigned color,unsigned rcpc,unsigned slot,unsigned tid);
void dual_stop(void);
static inline int dual_scalar(unsigned kind,unsigned slot){
    return (kind==5 || kind==7) && (slot==12 || slot==13 || slot==20 || slot==21);
}
