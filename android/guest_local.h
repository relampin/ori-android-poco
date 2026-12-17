#pragma once
#include <stdint.h>

// The guest owns the values. A native executor selects one slot; switching
// stacks must never copy live TLS through a process-global staging area.
// This is NOT a lock on shared guest memory. Events, heap, COM and dispatch
// still require the cooperative executor's single-owner contract.
typedef struct {
    _Alignas(64) uint64_t tls[128];
    uint64_t last_error,tid;
} GuestLocal;
static GuestLocal guest_slots[MAX_WORKERS+1];
#if defined(ORI_LOGIC_TRIAL) || defined(ORI_CONTEXT_TEST)
static _Thread_local unsigned active_worker;
#else
// Freestanding offline builds have only one host executor and no Bionic.
static unsigned active_worker;
#endif
#define guest_local (guest_slots[active_worker])

static inline void guest_init_slot(unsigned slot,uint64_t tid){
    guest_slots[slot]=(GuestLocal){.tid=tid};
}
// Only called after a valid generation has been assigned. The profiler
// observes a published slot, never the monitor thread's own TLS selector.
static unsigned observed_worker;
static inline void guest_switch_to(unsigned slot){
    active_worker=slot;
    __atomic_store_n(&observed_worker,slot,__ATOMIC_RELAXED);
}
