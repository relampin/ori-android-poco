#include "cpu.h"
#include <stdio.h>
void F_1400033f8(CPU *);
void F_160fcf860(CPU *);
void F_16382b150(CPU *);

// Independent smoke test for a real device via adb shell, without any game data.
int main(void) {
    uint64_t stack[8] = {0}, context[5] = {0, 0, 0, 0, 0x10000000};
    CPU state = {0};
    state.rsp = (uintptr_t)stack;
    state.rcx = 0xe06d7363;
    F_1400033f8(&state);
    if (state.rax != 1 || state.rsp != (uintptr_t)(stack+1)) return 1;
    state.rcx = (uintptr_t)context;
    state.rdx = 7;
    F_160fcf860(&state);
    if (state.rax != context[4] + 944 + 7*48 || state.rsp != (uintptr_t)(stack+2)) return 2;
    state.rcx = 0x0000000100000002ULL;
    F_16382b150(&state);
    if (state.rax != 0xfffffffffffffffeULL || state.rsp != (uintptr_t)(stack+3)) return 3;
    puts("ARM64 probe OK (3 isolated calls)");
    return 0;
}
