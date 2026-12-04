#pragma once
#include "receiver.h"
namespace BridgeClient {
struct CacheHeader {
    uint32_t generation, length, crc;
    bool matches(uint32_t configured) const {
        return generation == configured && length > 0 && length <= 65536;
    }
};
inline size_t cacheWireLimit(Sync::Slot slot) {
    return slot == Sync::News ? Sync::NewsMaxBytes : slot == Sync::GitHub ? Sync::GitHubMaxBytes : 65536;
}
inline bool cacheAllowed(Sync::Slot slot, bool spiffs, size_t length) {
    return Sync::bridgeSlot(slot) && length && length <= cacheWireLimit(slot) &&
           ((slot != Sync::GitHub && slot != Sync::News) || spiffs);
}
static_assert(sizeof(CacheHeader) == 12, "Keep the existing M5 cache layout");
// Non-weather and legacy records keep their original twelve-byte header.
struct CacheEnvelope {
    CacheHeader base;
    uint32_t revision;
    static size_t size(uint32_t revision) {
        return revision ? sizeof(CacheEnvelope) : sizeof(CacheHeader);
    }
    static bool decode(const void *record, size_t bytes, uint32_t generation, uint32_t revision, CacheHeader &header) {
        CacheEnvelope stored{};
        if (bytes <= size(revision)) return false;
        memcpy(&stored, record, size(revision));
        header = stored.base;
        return header.matches(generation) && stored.revision == revision;
    }
};
static_assert(sizeof(CacheEnvelope) == 16, "Weather cache record alignment");
inline bool restorePacket(Sync::Receiver &receiver, Sync::Slot slot, uint32_t generation,
                          const CacheHeader &header, const char *data, size_t size,
                          uint32_t checksum, int64_t now) {
    return header.matches(generation) && size <= cacheWireLimit(slot) && size == header.length &&
           checksum == header.crc &&
           !strcmp(receiver.accept(data, size, slot, Sync::Origin::Cache, now, false), "OK");
}
struct WriteWindow {
    bool attempted = false;
    uint32_t last = 0;
    bool due(uint32_t now) const { return !attempted || now - last >= 300000; }
    void started(uint32_t now) {
        attempted = true;
        last = now;
    }
};
} // namespace BridgeClient
