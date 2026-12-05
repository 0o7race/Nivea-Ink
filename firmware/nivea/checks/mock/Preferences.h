#pragma once
#include <cassert>
#include <cstddef>
#include <cstring>

namespace FakeNvs {
inline bool openFails = false, writeFails = false;
inline unsigned writes = 0;
inline unsigned char payload[64]{};
inline size_t size = 0;
}

class Preferences {
  public:
    bool begin(const char *name, bool) {
        assert(!std::strcmp(name, "nivea-focus"));
        return !FakeNvs::openFails;
    }
    size_t putBytes(const char *key, const void *record, size_t length) {
        assert(!std::strcmp(key, "state1"));
        ++FakeNvs::writes;
        if (FakeNvs::writeFails)
            return 0;
        assert(length <= sizeof FakeNvs::payload);
        std::memcpy(FakeNvs::payload, record, length);
        FakeNvs::size = length;
        return length;
    }
};
