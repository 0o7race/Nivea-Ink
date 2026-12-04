#pragma once
#include <cstddef>
#include <cstdint>

namespace CacheMount {
constexpr uint32_t Address = 0xc90000, Bytes = 0x360000;
enum class Attempt { Mounted, MountFailed, DriverError };
enum class State { Mounted, Initialized, Absent, Unexpected, DriverError, NonBlank, ReadFailed,
                   FormatFailed, DetachFailed, RemountFailed, ProbeFailed };

inline bool ready(State state) { return state == State::Mounted || state == State::Initialized; }
inline const char *describe(State state) {
    switch (state) {
    case State::Mounted: return "SPIFFS mounted";
    case State::Initialized: return "SPIFFS initialized / mounted";
    case State::Absent: return "SPIFFS partition absent";
    case State::Unexpected: return "SPIFFS layout rejected";
    case State::DriverError: return "SPIFFS driver error";
    case State::NonBlank: return "SPIFFS nonblank / preserved";
    case State::ReadFailed: return "SPIFFS blank check failed";
    case State::FormatFailed: return "SPIFFS format failed";
    case State::DetachFailed: return "SPIFFS detach failed";
    case State::RemountFailed: return "SPIFFS remount failed";
    case State::ProbeFailed: return "SPIFFS R/W check failed";
    }
    return "SPIFFS unavailable";
}

// Called once before networking. The port only addresses the named data/spiffs partition.
template<class Port, class Partition>
State initialize(Port &fs, const Partition *p) {
    if (!p) return State::Absent;
    if (!fs.isSpiffs(*p) || p->address != Address || p->size != Bytes || p->encrypted)
        return State::Unexpected;
    const Attempt first = fs.mount();
    if (first == Attempt::Mounted) return State::Mounted;
    if (first != Attempt::MountFailed) return State::DriverError;

    uint8_t chunk[1024];
    static_assert(Bytes % sizeof(chunk) == 0, "scan the exact partition");
    for (size_t off = 0; off < Bytes; off += sizeof(chunk)) {
        if (!fs.read(p, off, chunk, sizeof(chunk))) return State::ReadFailed;
        for (uint8_t byte : chunk)
            if (byte != 0xff) return State::NonBlank;
    }
    if (!fs.initializeBlank()) return State::FormatFailed;
    if (!fs.unmount()) return State::DetachFailed;
    if (fs.mount() != Attempt::Mounted) return State::RemountFailed;
    if (!fs.probe()) {
        fs.unmount();
        return State::ProbeFailed;
    }
    return State::Initialized;
}
} // namespace CacheMount
