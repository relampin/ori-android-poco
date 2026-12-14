#pragma once
#include <stdint.h>
#include <stddef.h>

typedef struct {
    uint64_t filetime, ticks, pid, tid;
} Platform;
enum { REACHED_UNITY = 1, UNKNOWN_API, BAD_CALL, BAD_OPCODE, BAD_IMAGE, BAD_STATE, EXIT_EARLY };
enum { IMAGE_BYTES = 650752 };
_Noreturn void boot_stop(unsigned code, const char *detail, uint64_t at, uint64_t extra);
_Noreturn void boot_start(const unsigned char *raw, size_t size, const Platform *platform);
#ifdef LOAD_UNITY
int host_pages(uintptr_t address, size_t size, unsigned mode);
uint64_t thread_clock_100ns(void);
uint64_t host_ticks(void);
int host_usage_100ns(uint64_t *user,uint64_t *system);
void host_delay(uint64_t nanoseconds);
void host_random(void *dest,size_t len);
void calendar_time(uint16_t *out,int local);
#endif
