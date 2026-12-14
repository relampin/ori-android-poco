#pragma once

#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/uio.h>
#include <unistd.h>

// Included only by the trial build's copy of spirv_compression.cpp.
// Keep DXVK's vector layout and use the original decompressor in both modes.
namespace dxvk::ori {
  using Words = std::vector<uint64_t>;

  static int openPrivateFile() {
    const char* path = std::getenv("ORI_SHADER_CACHE_DIR");
    if (!path || path[0] != '/')
      return -1;

    int dir = open(path, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    if (dir < 0)
      return -1;

    struct stat st{};
    int fd = -1;
    if (!fstat(dir, &st) && st.st_uid == geteuid() && !(st.st_mode & S_IWOTH)) {
      char name[64];
      std::snprintf(name, sizeof(name), ".ori-spirv-%ld", long(getpid()));
      fd = openat(dir, name, O_RDWR | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
      // The file lives only as long as the private descriptor. No guest path
      // is used and no earlier session's data can be read or overwritten.
      if (fd >= 0 && unlinkat(dir, name, 0)) {
        close(fd);
        fd = -1;
      }
    }
    close(dir);
    return fd;
  }

  static bool enoughSpace(int fd) {
    struct statvfs st{};
    return !fstatvfs(fd, &st) && uint64_t(st.f_bavail) * st.f_frsize >= (256ull << 20);
  }

  static bool transfer(int fd, uint64_t at, void* buffer, size_t size, bool writing) {
    auto* p = static_cast<unsigned char*>(buffer);
    while (size) {
      ssize_t n = writing ? pwrite(fd, p, size, at) : pread(fd, p, size, at);
      if (n < 0 && errno == EINTR)
        continue;
      if (n <= 0)
        return false;
      at += n;
      p += n;
      size -= n;
    }
    return true;
  }

  static bool writeRecord(int fd, uint64_t at, Words& mask, Words& body) {
    // Submit both vectors without a contiguous staging copy. Resume short
    // writes at the exact byte, including a split in the middle of a word.
    const size_t a = mask.size() * 8, b = body.size() * 8;
    const iovec parts[] = {{mask.data(), a}, {body.data(), b}};
    ssize_t written;
    do {
      written = pwritev(fd, parts, 2, at);
    } while (written < 0 && errno == EINTR);
    if (written < 0 && (errno == ENOSYS || errno == EOPNOTSUPP))
      return transfer(fd, at, mask.data(), a, true)
          && transfer(fd, at + a, body.data(), b, true);
    if (written <= 0)
      return false;
    size_t done = size_t(written);
    if (done == a + b)
      return true;
    if (done < a) {
      if (!transfer(fd, at + done, reinterpret_cast<char*>(mask.data()) + done, a - done, true))
        return false;
      done = a;
    }
    return done < a + b && transfer(fd, at + done,
      reinterpret_cast<char*>(body.data()) + (done - a), a + b - done, true);
  }

  static uint64_t checksum(const Words& data, uint64_t value = 14695981039346656037ull) {
    for (auto word : data)
      value = (value ^ word) * 1099511628211ull;
    return value;
  }

  static uint64_t cachedBytes=0;
  extern "C" __attribute__((visibility("default"))) uint64_t oriCachedShaderBytes(){
    return __atomic_load_n(&cachedBytes,__ATOMIC_RELAXED);
  }
  class ShaderPages {
    static constexpr uint64_t Limit = 1ull << 30;
    static constexpr uint64_t CheckInterval = 16ull << 20;
    int fd = -1;
    std::mutex writer;
    uint64_t end = 0;
    uint64_t nextCheck = 0;
    unsigned retryAfter = 0;
    // The lock protects the readback buffer. Large shaders never need a
    // second full-size temporary allocation while their vectors are live.
    unsigned char verify[32 * 1024];

    bool pauseWrites() {
      retryAfter = 63;
      nextCheck = end;
      return false;
    }

    bool matches(const Words& mask, const Words& body) {
      size_t first = mask.size() * 8;
      size_t total = first + body.size() * 8;
      for (size_t off = 0; off < total;) {
        size_t n = total - off;
        if (n > sizeof(verify)) n = sizeof(verify);
        if (!transfer(fd, end + off, verify, n, false))
          return false;
        size_t prefix = off < first ? first - off : 0;
        if (prefix > n) prefix = n;
        if (prefix && std::memcmp(verify, reinterpret_cast<const char*>(mask.data()) + off, prefix))
          return false;
        if (n > prefix && std::memcmp(verify + prefix,
            reinterpret_cast<const char*>(body.data()) + (off + prefix - first), n - prefix))
          return false;
        off += n;
      }
      return true;
    }

  public:
    ~ShaderPages() {
      if (fd >= 0)
        close(fd);
    }

    bool store(Words& mask, Words& body) {
      size_t bytes = (mask.size() + body.size()) * 8;
      if (mask.empty() || body.empty() || bytes < 1024 || bytes > CheckInterval)
        return false;

      std::lock_guard<std::mutex> lock(writer);
      if (bytes > Limit - end)
        return false;
      if (retryAfter) {
        --retryAfter;
        return false;
      }
      // The Android cache directory may become available after initial
      // shader setup. Never replace a descriptor with published records.
      if (fd < 0) {
        fd = openPrivateFile();
        if (fd < 0) return pauseWrites();
      }

      if (end >= nextCheck) {
        if (!enoughSpace(fd)) return pauseWrites();
        nextCheck = end + CheckInterval;
      }

      // Release neither vector until a complete byte-for-byte readback succeeds.
      if (!writeRecord(fd, end, mask, body) || !matches(mask, body))
        return pauseWrites();

      Words ref{end, bytes / 8, checksum(body, checksum(mask))};
      end += bytes;
      __atomic_store_n(&cachedBytes,end,__ATOMIC_RELAXED);
      ref.swap(mask);
      Words().swap(body);
      return true;
    }

    // Records are immutable once published. Concurrent reads need no writer lock.
    Words load(const Words& ref, uint32_t dwords) const {
      const uint64_t maskWords = (uint64_t(dwords) + 31) / 32;
      if (fd < 0 || ref.size() != 3 || ref[1] <= maskWords || ref[1] > CheckInterval / 8
       || ref[0] > Limit - ref[1] * 8)
        throw DxvkError("Invalid private shader reference");

      Words data(ref[1]);
      if (!transfer(fd, ref[0], data.data(), data.size() * 8, false) || checksum(data) != ref[2])
        throw DxvkError("Private shader read or integrity failure");
      return data;
    }
  };

  static ShaderPages& shaderPages() {
    static ShaderPages pages;
    return pages;
  }
}
