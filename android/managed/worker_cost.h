#pragma once
#include <stdint.h>

// One host thread owns the meter. A guest slot can be recycled during a
// window, so retain the virtual thread ID of every generation separately.
enum { WORKER_WINDOW=120, WORKER_SLOTS=41, WORKER_ROWS=96 };
typedef struct {
    uint64_t ticks; // 100 ns of thread CPU time, not wall time
    unsigned id,tid,switches,presents;
} WorkerCostRow;
typedef struct {
    unsigned visit,last,active,error,count,switches;
    uint64_t start,previous;
    unsigned index[WORKER_SLOTS]; // one-based index of latest generation
    WorkerCostRow rows[WORKER_ROWS];
} WorkerCost;
typedef void (*WorkerCostSink)(unsigned,const WorkerCost *);
void ori_worker_frame(unsigned frame,int level,unsigned color,WorkerCostSink emit);

static inline WorkerCostRow *worker_cost_row(WorkerCost *m,unsigned id,unsigned tid){
    if(id>=WORKER_SLOTS){m->error=2;return 0;}
    unsigned i=m->index[id];
    if(i && m->rows[i-1].tid==tid)return &m->rows[i-1];
    if(m->count==WORKER_ROWS){m->error=2;return 0;}
    WorkerCostRow *r=&m->rows[m->count++];
    m->index[id]=m->count;
    *r=(WorkerCostRow){.id=id,.tid=tid};
    return r;
}

static inline void worker_cost_charge(WorkerCost *m,unsigned id,unsigned tid,uint64_t now,int switched){
    if(!now || now<m->previous){m->error=1;return;}
    WorkerCostRow *r=worker_cost_row(m,id,tid);
    if(!r)return;
    r->ticks+=now-m->previous;
    m->previous=now;
    r->switches+=switched;
}

static inline void worker_cost_switch(WorkerCost *m,unsigned id,unsigned tid,uint64_t (*clock_ticks)(void)){
    if(!m->active)return;
    ++m->switches;
    if(!m->error)worker_cost_charge(m,id,tid,clock_ticks(),1);
}

static inline void worker_cost_frame(WorkerCost *m,unsigned frame,int level,unsigned color,
                                     unsigned id,unsigned tid,uint64_t (*clock_ticks)(void),WorkerCostSink emit){
    if(!frame || level!=299){m->visit=m->active=0;return;}
    if(!m->visit || frame!=m->last+1){
        m->visit=frame;
        m->active=0;
    }
    m->last=frame;
    // PixelCopy normally samples every 100 frames. Drop a partial window
    // on lost color, a stale sample or a sample from the previous scene.
    if(color<m->visit || color>frame || frame-color>WORKER_WINDOW){m->active=0;return;}
    if(m->active && !m->error){
        WorkerCostRow *r=worker_cost_row(m,id,tid);
        if(r)++r->presents;
    }
    if(frame%WORKER_WINDOW)return;
    if(m->active){
        if(!m->error)worker_cost_charge(m,id,tid,clock_ticks(),0);
        emit(frame,m);
    }
    // Exclude reporting and resetting the counters from both windows.
    for(unsigned i=0;i<WORKER_SLOTS;i++)m->index[i]=0;
    m->count=m->switches=0;
    m->active=1;
    m->start=m->previous=clock_ticks();
    m->error=!m->start;
}
