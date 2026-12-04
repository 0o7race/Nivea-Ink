#pragma once
#include "clock_format.h"

namespace Sync {
enum class CalendarReason { None, Unconfigured, ReadError };
struct CalendarSnapshot {
    CalendarReason reason = CalendarReason::None;
    int64_t at = UnknownTime;
    int64_t nextStart = UnknownTime;
    unsigned titleSize = 0;
    char title[256 * 4 + 1]{};
};
constexpr int CalendarSnapshotMaxBytes = 512 * 1024;

// The writable HTTP buffer must include a spare byte at body[size]. The result is safe to pass by value.
bool readCalendarSnapshot(char *body, size_t size, CalendarSnapshot &result);
} // namespace Sync
