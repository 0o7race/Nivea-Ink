#pragma once
#include "cache_mount.h"
#include "cache_files.h"
#include <cassert>
#include <cstdlib>
#include <string>

namespace MountTests {
using namespace CacheMount;
struct Partition {
    size_t address = Address, size = Bytes;
    bool encrypted = false, subtypeMatches = true;
};
struct Volume {
    Attempt first = Attempt::MountFailed, second = Attempt::Mounted;
    bool formatOk = true, detachOk = true, probeOk = true;
    size_t dirtyByte = Bytes, failRead = Bytes, scanned = 0;
    int mounts = 0, formats = 0, probes = 0, unmounts = 0;
    bool isSpiffs(const Partition &p) { return p.subtypeMatches; }
    Attempt mount() { return ++mounts == 1 ? first : second; }
    bool read(const Partition *, size_t offset, uint8_t *dst, size_t n) {
        assert(offset == scanned && n <= Bytes - scanned && mounts == 1 && !formats);
        if (offset == failRead) return false;
        std::memset(dst, 0xff, n);
        if (dirtyByte >= offset && dirtyByte - offset < n) dst[dirtyByte - offset] = 0xfe;
        scanned += n;
        return true;
    }
    bool initializeBlank() { assert(scanned == Bytes && dirtyByte == Bytes && formats == 0); ++formats; return formatOk; }
    bool probe() { assert(mounts == 2 && formats == 1); ++probes; return probeOk; }
    bool unmount() { ++unmounts; return detachOk; }
};
inline void run() {
    Partition p;
    Volume fs;
    assert(initialize(fs, &p) == State::Initialized && fs.scanned == Bytes && fs.probes == 1);
    fs = {}; fs.first = Attempt::Mounted;
    assert(initialize(fs, &p) == State::Mounted && !fs.formats && !fs.scanned && !fs.probes);
    fs = {}; fs.first = Attempt::DriverError;
    assert(initialize(fs, &p) == State::DriverError && !fs.scanned && !fs.formats);
    for (size_t pos : {size_t(0), size_t(1024), size_t(Bytes - 1)}) {
        fs = {}; fs.dirtyByte = pos;
        assert(initialize(fs, &p) == State::NonBlank && !fs.formats && fs.mounts == 1);
    }
    fs = {}; fs.failRead = Bytes - 1024;
    assert(initialize(fs, &p) == State::ReadFailed && !fs.formats);
    fs = {}; fs.formatOk = false;
    assert(initialize(fs, &p) == State::FormatFailed && fs.mounts == 1 && !fs.probes);
    fs = {}; fs.detachOk = false;
    assert(initialize(fs, &p) == State::DetachFailed && fs.mounts == 1 && !fs.probes);
    fs = {}; fs.second = Attempt::MountFailed;
    assert(initialize(fs, &p) == State::RemountFailed && fs.formats == 1 && !fs.probes);
    fs = {}; fs.probeOk = false;
    assert(initialize(fs, &p) == State::ProbeFailed && fs.unmounts == 2);
    for (State state : {State::Absent, State::Unexpected, State::DriverError, State::NonBlank,
                        State::ReadFailed, State::FormatFailed, State::DetachFailed, State::RemountFailed, State::ProbeFailed})
        assert(!ready(state));
    fs = {};
    assert(initialize(fs, static_cast<const Partition *>(nullptr)) == State::Absent);
    for (Partition bad : {Partition{0, Bytes}, Partition{Address, Bytes - 1},
                          Partition{Address, Bytes, true}, Partition{Address, Bytes, false, false}})
        assert(initialize(fs, &bad) == State::Unexpected && fs.mounts == 0 && !fs.formats);
    std::string probe = std::string(std::getenv("NIVEA_CACHE_TEST_DIR")) + "/probe";
    assert(CacheFiles::verifyNewVolume(probe.c_str()) && !CacheFiles::open(probe.c_str(), "rb"));
    assert(!CacheFiles::verifyNewVolume((probe + "/missing/file").c_str()));
    std::puts("PASS SPIFFS full blank scan; mounted, dirty incl last byte, read/format/remount/probe faults; layout guard, no retries, file R/W/remove.");
}
} // namespace MountTests
