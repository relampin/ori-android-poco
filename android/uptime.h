#pragma once
#include <stdint.h>
#include <time.h>

// Mac CLOCK_UPTIME_RAW excludes suspend time. Use Android's monotonic uptime.
#define CLOCK_UPTIME_RAW CLOCK_MONOTONIC_RAW
static inline uint64_t clock_gettime_nsec_np(clockid_t clock_id) {
    struct timespec ts;
    if (clock_gettime(clock_id, &ts) != 0) return 0;
    return (uint64_t)ts.tv_sec * UINT64_C(1000000000) + ts.tv_nsec;
}
