// Standalone Arm libGPUCounters probe. Device-wide counts, no app hooks or GPU work.
#include <hwcpipe/sampler.hpp>
#include <cerrno>
#include <cinttypes>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <unistd.h>

namespace {
namespace hw = hwcpipe::device::hwcnt;

// Keep the clock metadata from the very same sample as the high-level counters.
// The standard frontend exposes its start timestamp only.
struct TimedSample : hw::sample {
    inline static uint64_t durationNs, gpuCycles;
    inline static bool hasCycles;
    TimedSample(hw::reader& reader, std::error_code& ec) : hw::sample(reader, ec) {
        if (ec) return;
        auto& meta = get_metadata();
        durationNs = meta.timestamp_ns_end > meta.timestamp_ns_begin
            ? meta.timestamp_ns_end - meta.timestamp_ns_begin : 0;
        hasCycles = reader.get_features().has_gpu_cycle;
        gpuCycles = hasCycles ? meta.gpu_cycle : 0;
    }
};
struct Policy : hwcpipe::detail::hwcpipe_backend_policy {
    using sample_type = TimedSample;
};

struct Counter { hwcpipe_counter id; const char* label; bool enabled = false; };
Counter counters[] = {
    // G615/G715 use GPU_ITER_ACTIVE for this metric. GPU_ACTIVE has a CSF erratum.
    {MaliGPUActiveCy, "active_cycles"},
    {MaliFragQueueActiveCy, "frag_queue_cycles"},
    {MaliVertQueueActiveCy, "vert_queue_cycles"},
    {MaliCompQueueActiveCy, "compute_queue_cycles"},
    {MaliExtBusRdBy, "external_read_bytes"},
    {MaliExtBusWrBy, "external_write_bytes"},
};

int failure(const char* step, const std::error_code& ec) {
    std::fprintf(stderr, "error stage=%s code=%d reason=%s\n", step, ec.value(), ec.message().c_str());
    return 1;
}

int collect(hwcpipe::sampler<Policy>& sampler, int count) {
    std::printf("epoch_ms,interval_ns,gpu_clock_cycles");
    for (const auto& c : counters) if (c.enabled) std::printf(",%s", c.label);
    std::puts("");
    for (int i = 0; i < count; ++i) {
        timespec pause{0, 250000000};
        while (nanosleep(&pause, &pause) && errno == EINTR) {}
        if (auto ec = sampler.sample_now()) return failure("sample", ec);
        timespec now{};
        clock_gettime(CLOCK_REALTIME, &now);
        hwcpipe::counter_sample values[sizeof counters / sizeof *counters];
        unsigned n = 0;
        for (const auto& c : counters) {
            if (!c.enabled) continue;
            if (auto ec = sampler.get_counter_value(c.id, values[n++])) return failure(c.label, ec);
        }
        std::printf("%" PRIu64 ",%" PRIu64 ",",
                    uint64_t(now.tv_sec) * 1000 + now.tv_nsec / 1000000, TimedSample::durationNs);
        if (TimedSample::hasCycles) std::printf("%" PRIu64, TimedSample::gpuCycles);
        for (unsigned j = 0; j < n; ++j) {
            const auto& v = values[j];
            if (v.type == hwcpipe::counter_sample::type::uint64) std::printf(",%" PRIu64, v.value.uint64);
            else std::printf(",%.0f", v.value.float64);
        }
        std::puts("");
    }
    return 0;
}
}

int main(int argc, char** argv) {
    char* end = nullptr;
    long count = argc == 2 ? std::strtol(argv[1], &end, 10) : 8;
    if (argc > 2 || count < 1 || count > 40 || (end && *end)) return 2;
    std::setvbuf(stdout, nullptr, _IOLBF, 0);
    alarm(15);
    // Check only the intended mobile driver and report access errors directly.
    {
        auto handle = hwcpipe::device::handle::create("/dev/mali0");
        if (!handle) return failure("open_mali0", {errno, std::generic_category()});
    }
    hwcpipe::gpu gpu(0);
    if (!gpu) {
        std::fprintf(stderr, "error stage=gpu reason=device_query_failed_or_unknown_product\n");
        return 1;
    }
    std::fprintf(stderr, "scope=device product_id=0x%" PRIx64 " shader_cores=%" PRIu64 " bus_bits=%" PRIu64 "\n",
                 gpu.get_constants().gpu_id, gpu.num_shader_cores(), gpu.bus_width());
    hwcpipe::sampler_config config(gpu);
    for (auto& c : counters) {
        auto ec = config.add_counter(c.id);
        if (ec && c.id == MaliGPUActiveCy) return failure(c.label, ec);
        if (ec) std::fprintf(stderr, "unsupported=%s\n", c.label);
        c.enabled = !ec;
    }
    hwcpipe::sampler<Policy> sampler(config);
    if (auto ec = sampler.start_sampling()) return failure("start", ec);
    const int result = collect(sampler, int(count));
    if (auto ec = sampler.stop_sampling()) return failure("stop", ec);
    return result;
}
