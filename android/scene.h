#pragma once
#include <stdint.h>
#define SCENE_COUNT 59
#if SCENE_COUNT > 63
#error Scene indices exceed the positive Java long mask
#endif
enum { STARTUP_LEVEL=6, STARTUP_SHARED=7, SHARED_307=8, EFFECT_STREAM=13 };
extern const unsigned char *scene_inputs[SCENE_COUNT];
extern unsigned scene_sizes[SCENE_COUNT],scene_read[SCENE_COUNT];
extern uint64_t scene_queries;
