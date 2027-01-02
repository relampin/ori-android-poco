#pragma once

// Owned by the render worker. "shown" counts successful non-test presents.
typedef struct {
    unsigned entered, done, shaders, last_probe, probes;
} StartupPresent;

static inline int startup_probe(StartupPresent *s, int scene, unsigned shown,
        unsigned color, unsigned shaders, unsigned keys, unsigned sync, unsigned flags){
    if(s->done)return 0;
    if(scene!=307 || keys){
        if(s->entered || keys || scene==8 || scene==299)s->done=1;
        return 0;
    }
    unsigned advanced=s->entered && shaders>s->shaders;
    s->entered=1;
    s->shaders=shaders;
    // No consecutive tests, even after a failed real Present. Never thin a
    // black/stale image, a synchronized present, or a special DXGI request.
    if(!advanced || !color || color>shown || shown-color>120 || sync || flags ||
       s->last_probe==shown)return 0;
    s->last_probe=shown;
    ++s->probes;
    return 1;
}
