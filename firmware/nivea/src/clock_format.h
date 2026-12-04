#pragma once
#include "gregorian_calendar.h"
#include <cstdint>
#include <cstring>
#include <cstdio>
#include "services.h"

namespace Sync {
constexpr int64_t UnknownTime = INT64_MIN;
constexpr int64_t Day = 86400000;
inline int digits(const char *p, int n) {
    int v = 0;
    while (n--) {
        if (*p < '0' || *p > '9')
            return -1;
        v = v * 10 + (*p++ - '0');
    }
    return v;
}
inline int64_t civil(const char *s) {
    if (s[4] != '-' || s[7] != '-')
        return UnknownTime;
    const Gregorian::Date date{digits(s, 4), digits(s + 5, 2), digits(s + 8, 2)};
    int32_t day;
    return Gregorian::toDayNumber(date, day) ? day : UnknownTime;
}
inline int64_t timestampMs(const char *s) {
    size_t n = strlen(s);
    if (n < 20 || n > 29)
        return UnknownTime;
    auto days = civil(s);
    int h = digits(s + 11, 2), m = digits(s + 14, 2), sec = digits(s + 17, 2);
    if (days == UnknownTime || s[10] != 'T' || s[13] != ':' || s[16] != ':' || h < 0 || h > 23 ||
        m < 0 || m > 59 || sec < 0 || sec > 59)
        return UnknownTime;
    size_t i = 19;
    int fraction = 0;
    if (s[i] == '.') {
        size_t start = ++i;
        int scale = 100;
        while (i < n && s[i] >= '0' && s[i] <= '9' && scale) {
            fraction += scale * (s[i++] - '0');
            scale /= 10;
        }
        if (i == start)
            return UnknownTime;
    }
    int minutes = 0;
    if (i + 1 == n && s[i] == 'Z') {
    } else if (i + 6 == n && (s[i] == '+' || s[i] == '-') && s[i + 3] == ':') {
        int oh = digits(s + i + 1, 2), om = digits(s + i + 4, 2);
        if (oh < 0 || oh > 23 || om < 0 || om > 59)
            return UnknownTime;
        minutes = (oh * 60 + om) * (s[i] == '-' ? -1 : 1);
    } else
        return UnknownTime;
    return days * Day + ((h * 60 + m - minutes) * 60 + sec) * 1000LL + fraction;
}

// The paired offset describes how the PCF8563 wall clock is set.
inline int64_t rtcUtc(const RtcReading &r, int offsetMinutes) {
    if (!Services::localDate(r).year || r.hour > 23 || r.minute > 59 || r.second > 59)
        return UnknownTime;
    char s[32];
    std::snprintf(s, sizeof s, "%04u-%02u-%02uT%02u:%02u:%02uZ", r.year, r.month, r.day,
                  r.hour, r.minute, r.second);
    auto ms = timestampMs(s);
    return ms == UnknownTime ? ms : ms - offsetMinutes * 60000LL;
}

// Protocol time remains absolute. Formatting never consults the host or RTC zone.
inline void beijingTimeMs(int64_t ms, char (&out)[16]) {
    if (ms == UnknownTime) {
        std::snprintf(out, sizeof out, "--");
        return;
    }
    ms += 8 * 3600000LL;
    const int64_t day = (ms - (ms < 0 ? Day - 1 : 0)) / Day;
    const int minute = int((ms - day * Day) / 60000);
    const auto date = Gregorian::Detail::fromDayNumberUnchecked(day);
    std::snprintf(out, sizeof out, "%02d-%02d %02d:%02d",
                  date.month, date.day, minute / 60, minute % 60);
}
inline void beijingTime(const char *iso, char (&out)[16]) {
    beijingTimeMs(iso ? timestampMs(iso) : UnknownTime, out);
}
}
