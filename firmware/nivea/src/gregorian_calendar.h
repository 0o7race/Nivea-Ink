#pragma once
#include <cstdint>

namespace Gregorian {
constexpr int FirstYear = 1;
constexpr int LastYear = 9999;
constexpr int DaysPerWeek = 7;
constexpr int GridRows = 6;
constexpr int GridSize = GridRows * DaysPerWeek;

struct Date {
    int year, month, day;
};
struct YearMonth {
    int year, month;
};
enum class Weekday { Monday, Tuesday, Wednesday, Thursday, Friday, Saturday, Sunday, Invalid };
enum class WeekStart { Monday, Sunday };
enum class MonthRelation { Previous, Current, Next };

struct DayCell {
    Date date;
    MonthRelation relation;
};
struct MonthGrid {
    DayCell cells[GridSize]; // Row-major, starting at the selected weekday.
};

inline bool isLeapYear(int year) {
    return year >= FirstYear && year <= LastYear &&
           year % 4 == 0 && (year % 100 != 0 || year % 400 == 0);
}
inline int daysInMonth(YearMonth month) {
    const int lengths[] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    if (month.year < FirstYear || month.year > LastYear || month.month < 1 || month.month > 12)
        return 0;
    return lengths[month.month - 1] + (month.month == 2 && isLeapYear(month.year));
}
inline bool isValidDate(Date date) {
    return date.day >= 1 && date.day <= daysInMonth({date.year, date.month});
}

namespace Detail {
// Inclusive Unix day numbers for 0001-01-01 and 9999-12-31.
constexpr int32_t FirstDay = -719162;
constexpr int32_t LastDay = 2932896;

// March-based 400-year cycle shared with the existing protocol clock formatter.
inline Date fromDayNumberUnchecked(int64_t day) {
    const int64_t shifted = day + 719468;
    const int64_t era = (shifted >= 0 ? shifted : shifted - 146096) / 146097;
    const int dayOfEra = int(shifted - era * 146097);
    const int yearOfEra = (dayOfEra - dayOfEra / 1460 + dayOfEra / 36524 - dayOfEra / 146096) / 365;
    const int dayOfYear = dayOfEra - (365 * yearOfEra + yearOfEra / 4 - yearOfEra / 100);
    const int marchMonth = (5 * dayOfYear + 2) / 153;
    const int month = marchMonth + (marchMonth < 10 ? 3 : -9);
    return {int(era * 400 + yearOfEra) + (month <= 2), month,
            dayOfYear - (153 * marchMonth + 2) / 5 + 1};
}
} // namespace Detail

// All bool-returning operations leave their output unchanged on failure.
inline bool toDayNumber(Date date, int32_t &day) {
    if (!isValidDate(date))
        return false;
    const int year = date.year - (date.month <= 2);
    const int era = year / 400;
    const int yearOfEra = year % 400;
    const int marchMonth = date.month + (date.month > 2 ? -3 : 9);
    day = era * 146097 + yearOfEra * 365 + yearOfEra / 4 - yearOfEra / 100 +
          (153 * marchMonth + 2) / 5 + date.day - 1 - 719468;
    return true;
}
inline bool fromDayNumber(int32_t day, Date &date) {
    if (day < Detail::FirstDay || day > Detail::LastDay)
        return false;
    date = Detail::fromDayNumberUnchecked(day);
    return true;
}

Weekday weekday(Date date);
bool shiftMonth(YearMonth month, int offset, YearMonth &result);
// Direct month lookup. Returns false if any of the 42 cells would fall outside the supported years.
bool buildMonthGrid(YearMonth month, MonthGrid &grid, WeekStart start = WeekStart::Monday);
} // namespace Gregorian
