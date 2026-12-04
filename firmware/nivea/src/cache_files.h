#pragma once
#include <cstdio>
#include <cstring>
#include <memory>

namespace CacheFiles {
using File = std::unique_ptr<FILE, decltype(&std::fclose)>;
inline File open(const char *path, const char *mode) {
    return File(std::fopen(path, mode), &std::fclose);
}
inline size_t length(FILE *file) {
    if (!file || std::fseek(file, 0, SEEK_END) != 0) return 0;
    const long size = std::ftell(file);
    return size > 0 && std::fseek(file, 0, SEEK_SET) == 0 ? size_t(size) : 0;
}
inline bool write(FILE *file, const void *header, size_t hlen, const void *data, size_t len) {
    if (!file) return false;
    const bool written = std::fwrite(header, 1, hlen, file) == hlen &&
                         std::fwrite(data, 1, len, file) == len;
    // fclose also flushes buffered writes; rotate the A/B record only on success.
    return std::fclose(file) == 0 && written;
}
// Called only on a freshly initialized volume, before cache restoration.
inline bool verifyNewVolume(const char *path) {
    constexpr char marker[] = "Nivea SPIFFS RW";
    auto out = open(path, "wb");
    if (!out) return false;
    bool ok = std::fwrite(marker, 1, sizeof(marker), out.get()) == sizeof(marker);
    ok = std::fclose(out.release()) == 0 && ok;
    auto in = open(path, "rb");
    char bytes[sizeof(marker)]{};
    ok = ok && length(in.get()) == sizeof(marker) &&
         std::fread(bytes, 1, sizeof(bytes), in.get()) == sizeof(bytes) &&
         std::memcmp(bytes, marker, sizeof(bytes)) == 0;
    in.reset();
    return std::remove(path) == 0 && ok;
}
} // namespace CacheFiles
