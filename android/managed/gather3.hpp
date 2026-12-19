#pragma once
#include "cpu.h"

// The four verified call sites extract one column of three 16-byte
// records. Return only the live outputs instead of round-tripping the
// guest register file (including all 16 XMM registers) through CPU.
namespace ori {
struct GatherResult {
    uint64_t last, offset, next, end;
};

inline __attribute__((always_inline)) GatherResult gather3(
        uint64_t cursor, uint64_t column, uint64_t records) {
    const uint64_t offset = static_cast<int32_t>(column);
    const uint64_t src = records + offset * 4;
    const uint64_t dst = rd64(cursor);
    // A destination may alias a later source. Keep each read paired
    // with its store, including the runtime's unaligned fences.
    wr32(dst, rd32(src));
    wr32(dst + 4, rd32(src + 16));
    const uint32_t last = rd32(src + 32);
    wr32(dst + 8, last);
    wr64(cursor, dst + 12);
    return {last, offset, src + 48, dst + 12};
}
}
