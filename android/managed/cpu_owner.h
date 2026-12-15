#pragma once
#include <stdint.h>
#include <stdatomic.h>

// Read from SIGURG on the same host thread. Never follow a guest pointer
// there. Recycled slots have distinct Win32 thread IDs.
_Static_assert(ATOMIC_LLONG_LOCK_FREE == 2, "requires lock-free 64-bit words");
extern _Atomic unsigned long long ori_cpu_owner __attribute__((visibility("hidden")));
static inline void publish_cpu_owner(unsigned slot,unsigned tid){
    atomic_store_explicit(&ori_cpu_owner,((uint64_t)tid<<32)|slot,memory_order_relaxed);
}
