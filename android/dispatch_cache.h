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
