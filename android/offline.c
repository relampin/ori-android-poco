// Only for the freestanding CPU test. The app uses Bionic and its JNI exit path.
#include "boot.h"
// Host hook fills the buffer from the PC's OS.
void host_random(void *dest,size_t len) {}
uint64_t thread_clock_100ns(void) { return 0; }
int host_usage_100ns(uint64_t *user,uint64_t *system) {
    *user=350;*system=80;
    return 1;
}
static uint64_t virtual_ticks=3123456789;
void host_delay(uint64_t ns){virtual_ticks+=ns;}
uint64_t host_ticks(void) { return virtual_ticks+=1000; }
void calendar_time(uint16_t *out,int local) {
    const uint16_t fields[]={2026,12,6,12,local?11:14,45,0,0};
    for(int i=0;i<8;i++) out[i]=fields[i];
}
// The CPU harness handles this call by updating its own page permissions.
int host_pages(uintptr_t address, size_t size, unsigned mode) { return 0; }
double sqrt(double value) {
    double result;
    __asm__("fsqrt %d0, %d1" : "=w"(result) : "w"(value));
    return result;
}
float sqrtf(float value) {
    float result;
    __asm__("fsqrt %s0, %s1" : "=w"(result) : "w"(value));
    return result;
}
_Noreturn void boot_stop(unsigned code, const char *detail, uint64_t at, uint64_t extra) {
    __builtin_trap();
}
size_t strlen(const char *s) {
    const char *end=s;
    while(*end)end++;
    return (size_t)(end-s);
}
void *memset(void *p, int v, size_t n) {
    unsigned char *b = p;
    while (n--) *b++ = v;
    return p;
}
void *memmove(void *p, const void *q, size_t n) {
    unsigned char *a = p;
    const unsigned char *b = q;
    if ((uintptr_t)a <= (uintptr_t)b) {
        for (size_t i = 0; i < n; ++i) a[i] = b[i];
    } else {
        while (n) { --n; a[n] = b[n]; }
    }
    return p;
}
void *memcpy(void *p, const void *q, size_t n) { return memmove(p,q,n); }

