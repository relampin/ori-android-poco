#pragma once
#include <stdint.h>
#define SCENE_COUNT 159
// JNI exports positive jlongs. Slot 63 is bit zero in the next word.
#define SCENE_WORD_BITS 63
#define SCENE_WORDS ((SCENE_COUNT + SCENE_WORD_BITS - 1) / SCENE_WORD_BITS)
static inline uint64_t scene_bit(unsigned i) { return 1ull << (i % SCENE_WORD_BITS); }
enum { STARTUP_LEVEL=6, STARTUP_SHARED=7, SHARED_307=8, EFFECT_STREAM=13 };
extern const unsigned char *scene_inputs[SCENE_COUNT];
extern unsigned scene_sizes[SCENE_COUNT],scene_read[SCENE_COUNT];
extern uint64_t scene_queries[SCENE_WORDS];
