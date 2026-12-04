#include "gregorian_calendar.h"

namespace Gregorian {
namespace {
int weekdayIndex(int32_t day) {
    // 1970-01-01 was Thursday. Normalize the remainder for earlier dates.
    const int index = (day + 3) % DaysPerWeek;
    return index < 0 ? index + DaysPerWeek : index;
}
} // namespace

Weekday weekday(Date date) {
    int32_t day;
    return toDayNumber(date, day) ? Weekday(weekdayIndex(day)) : Weekday::Invalid;
}

bool shiftMonth(YearMonth month, int offset, YearMonth &result) {
    if (!daysInMonth(month))
        return false;
    const int64_t index = (month.year - FirstYear) * 12 + (month.month - 1) + int64_t(offset);
    if (index < 0 || index >= (LastYear - FirstYear + 1) * 12)
        return false;
    result = {FirstYear + int(index / 12), 1 + int(index % 12)};
    return true;
}

bool buildMonthGrid(YearMonth month, MonthGrid &grid, WeekStart start) {
    int32_t first;
    if (!toDayNumber({month.year, month.month, 1}, first) ||
        (start != WeekStart::Monday && start != WeekStart::Sunday))
        return false;
    const int startIndex = start == WeekStart::Monday ? 0 : DaysPerWeek - 1;
    const int leading = (weekdayIndex(first) + DaysPerWeek - startIndex) % DaysPerWeek;
    const int32_t begin = first - leading;
    if (begin < Detail::FirstDay || begin + GridSize - 1 > Detail::LastDay)
        return false;

    const int32_t nextMonth = first + daysInMonth(month);
    for (int i = 0; i < GridSize; ++i) {
        const int32_t day = begin + i;
        const auto relation = day < first ? MonthRelation::Previous
                            : day < nextMonth ? MonthRelation::Current : MonthRelation::Next;
        grid.cells[i] = {Detail::fromDayNumberUnchecked(day), relation};
    }
    return true;
}
} // namespace Gregorian
