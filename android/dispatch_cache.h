#pragma once
// Memoize only the index. Never use guest memory as a function pointer.
// A reused entry must still be the first matching address in the current table.
static inline int dispatch_index(const GFunc *funcs,int count,uint64_t target){
    static unsigned memo[4096];
    unsigned key=(unsigned)((target>>4)^(target>>16)^(target>>28))&4095;
    unsigned idx=__atomic_load_n(memo+key,__ATOMIC_RELAXED);
    if(idx<(unsigned)count && funcs[idx].addr==target &&
       (!idx || funcs[idx-1].addr!=target))return (int)idx;
    int lo=0,hi=count;
    while(lo<hi){
        int mid=lo+(hi-lo)/2;
        if(funcs[mid].addr<target)lo=mid+1;
        else hi=mid;
    }
    if(lo<count && funcs[lo].addr==target)
        __atomic_store_n(memo+key,(unsigned)lo,__ATOMIC_RELAXED);
    return lo;
}

// Immutable lower bounds for each 256-byte region of a compiled module.
// Empty ranges, unaligned entries and duplicate addresses are all valid.
typedef struct {
    const GFunc *funcs;
    unsigned *bounds;
    uint64_t first;
    unsigned pages,count;
} DispatchRanges;
static inline void dispatch_prepare(DispatchRanges *r,unsigned *bounds,unsigned capacity,
                                    const GFunc *funcs,int count){
    r->pages=0;
    if(count<=0 || capacity<2)return;
    uint64_t first=funcs[0].addr>>8;
    uint64_t distance=(funcs[count-1].addr>>8)-first;
    if(distance>capacity-2)return;
    unsigned pages=(unsigned)distance+1;
    unsigned j=0;
    for(unsigned i=0;i<pages;i++){
        while(j<(unsigned)count && (funcs[j].addr>>8)<first+i)j++;
        bounds[i]=j;
    }
    bounds[pages]=count;
    *r=(DispatchRanges){funcs,bounds,first,pages,(unsigned)count};
}
static inline int dispatch_range_index(const DispatchRanges *r,const GFunc *funcs,int count,uint64_t target){
    uint64_t page=(target>>8)-r->first;
    if(page>=r->pages || funcs!=r->funcs || r->count!=(unsigned)count)
        return dispatch_index(funcs,count,target);
    unsigned lo=r->bounds[page],hi=r->bounds[page+1];
    // The real pages have a small number of entries, most often one or two.
    while(lo<hi && funcs[lo].addr<target)lo++;
    return (int)lo;
}
