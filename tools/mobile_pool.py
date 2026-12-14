"""Generate the Android-only memory pool code from the pinned source."""
import hashlib

def generate(src):
    if hashlib.sha256(src.encode()).hexdigest()!="82f285a95af9ed9b88366ab034f419ade9accfef3d65bf5c2b5a3bfc278f891a":
        raise ValueError("DXVK memory source has changed")
    edits=[
        ('#include "dxvk_device.h"','#include "dxvk_device.h"\n#include "pool_watch.h"'),
        ('type->heap->stats.memoryAllocated += size;', 'type->heap->stats.memoryAllocated += size;\n    ori_pool::add(size);'),
        ('type->heap->stats.memoryAllocated -= memory.memSize;', 'type->heap->stats.memoryAllocated -= memory.memSize;\n    ori_pool::release(memory.memSize);'),
        ('type->heap->stats.memoryUsed += memory.m_length;', '{ type->heap->stats.memoryUsed += memory.m_length; ori_pool::bind(memory.m_length); }'),
        ('memory.m_type->heap->stats.memoryUsed -= memory.m_length;', 'memory.m_type->heap->stats.memoryUsed -= memory.m_length;\n    ori_pool::unbind(memory.m_length);'),
        ('chunk->free(offset, length);', 'chunk->free(offset, length);\n    ori_pool::trim(type->chunks,chunk);'),
    ]
    for old,new in edits:
        if src.count(old)!=1:raise ValueError("Unexpected DXVK source "+old)
        src=src.replace(old,new)
    return src
