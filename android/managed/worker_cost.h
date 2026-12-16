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

// Read-only snapshot before ori_worker_frame updates the 120-frame window.
// Time since the last handoff still belongs to the active worker. Reuse
// the slow-frame thread clock so the split requires no extra clock calls.
typedef struct {
    uint64_t start,at,logic,render,other;
} WorkerMark;
typedef struct {
    uint64_t logic,render,other;
    int valid;
} WorkerSlice;
WorkerSlice ori_worker_slice(unsigned frame,uint64_t now);
static inline WorkerSlice worker_slice(const WorkerCost *m,WorkerMark *prev,
                                        unsigned frame,unsigned owner,uint64_t now){
    WorkerMark before=*prev;
    *prev=(WorkerMark){0};
    if(!m->active || m->error || !m->start || !frame || frame!=m->last+1 ||
       owner>=WORKER_SLOTS || now<m->previous || m->previous<m->start)
        return (WorkerSlice){0};
    WorkerMark cur={.start=m->start,.at=now};
    for(unsigned i=0;i<=m->count;i++){
        unsigned id=i<m->count?m->rows[i].id:owner;
        uint64_t ticks=i<m->count?m->rows[i].ticks:now-m->previous;
        if(id==0)cur.logic+=ticks;
        else if(id==11)cur.render+=ticks;
        else cur.other+=ticks;
    }
    if(cur.logic+cur.render+cur.other!=now-cur.start)return (WorkerSlice){0};
    *prev=cur;
    // The first frame after a report starts at the new window origin,
    // excluding the logging overhead charged to the host thread only.
    if(m->last%WORKER_WINDOW==0)before=(WorkerMark){.start=cur.start,.at=cur.start};
    if(before.start!=cur.start || before.at>now || before.logic>cur.logic ||
       before.render>cur.render || before.other>cur.other)return (WorkerSlice){0};
    return (WorkerSlice){cur.logic-before.logic,cur.render-before.render,
                         cur.other-before.other,1};
}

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
