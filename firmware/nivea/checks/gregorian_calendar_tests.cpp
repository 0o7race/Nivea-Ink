#include "gregorian_calendar.h"
#include "clock_format.h"
#include <cassert>
#include <climits>
#include <cstdio>
#include <cstring>
#include <initializer_list>

namespace {
using namespace Gregorian;

bool sameDate(Date a, Date b) {
    return a.year == b.year && a.month == b.month && a.day == b.day;
}

void dateRules() {
    assert(!isLeapYear(1900) && isLeapYear(2000) && isLeapYear(2024) && !isLeapYear(2100));
    assert(!isLeapYear(0) && !isLeapYear(10000));
    const int lengths[] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    for (int month = 1; month <= 12; ++month)
        assert(daysInMonth({2023, month}) == lengths[month - 1]);
    assert(daysInMonth({2024, 2}) == 29);
    assert(isValidDate({1900, 2, 28}) && !isValidDate({1900, 2, 29}));
    assert(isValidDate({2000, 2, 29}) && isValidDate({2024, 2, 29}));
    assert(!isValidDate({2100, 2, 29}) && !isValidDate({2024, 2, 30}));
    assert(!isValidDate({2024, 0, 1}) && !isValidDate({2024, 13, 1}));
    assert(!isValidDate({2024, 1, 0}) && !isValidDate({2024, 4, 31}));
    assert(!isValidDate({0, 12, 31}) && !isValidDate({10000, 1, 1}));
    assert(weekday({1900, 1, 1}) == Weekday::Monday);
    assert(weekday({1970, 1, 1}) == Weekday::Thursday);
    assert(weekday({1969, 12, 31}) == Weekday::Wednesday);
    assert(weekday({2000, 1, 1}) == Weekday::Saturday);
    assert(weekday({2024, 2, 29}) == Weekday::Thursday);
    assert(weekday({2100, 3, 1}) == Weekday::Monday);
    assert(weekday({2024, 1, -1}) == Weekday::Invalid);
}

void monthNavigation() {
    YearMonth month{};
    assert(shiftMonth({2024, 1}, -1, month) && month.year == 2023 && month.month == 12);
    assert(shiftMonth({2024, 12}, 1, month) && month.year == 2025 && month.month == 1);
    assert(shiftMonth({2024, 2}, 25, month) && month.year == 2026 && month.month == 3);
    assert(shiftMonth({2024, 2}, -25, month) && month.year == 2022 && month.month == 1);
    assert(!shiftMonth({1, 1}, -1, month) && !shiftMonth({9999, 12}, 1, month));
    assert(!shiftMonth({1, 13}, 0, month) && !shiftMonth({1, 1}, INT_MAX, month));
    assert(!shiftMonth({1, 1}, INT_MIN, month) && month.year == 2022 && month.month == 1);
}

void gridExamplesAndBounds() {
    static_assert(GridSize == 42, "fixed 6 by 7 calendar");
    MonthGrid grid{};
    assert(buildMonthGrid({2024, 2}, grid));
    assert(sameDate(grid.cells[0].date, {2024, 1, 29}));
    assert(sameDate(grid.cells[3].date, {2024, 2, 1}));
    assert(sameDate(grid.cells[31].date, {2024, 2, 29}));
    assert(sameDate(grid.cells[41].date, {2024, 3, 10}));
    assert(buildMonthGrid({2024, 2}, grid, WeekStart::Sunday));
    assert(sameDate(grid.cells[0].date, {2024, 1, 28}));
    assert(sameDate(grid.cells[4].date, {2024, 2, 1}));
    assert(sameDate(grid.cells[41].date, {2024, 3, 9}));
    assert(buildMonthGrid({2020, 8}, grid));
    assert(sameDate(grid.cells[35].date, {2020, 8, 31}));
    assert(grid.cells[35].relation == MonthRelation::Current);
    assert(buildMonthGrid({1, 1}, grid));
    assert(sameDate(grid.cells[0].date, {1, 1, 1}));
    assert(!buildMonthGrid({1, 1}, grid, WeekStart::Sunday));
    assert(!buildMonthGrid({9999, 12}, grid));
    assert(!buildMonthGrid({9999, 12}, grid, WeekStart::Sunday));
    assert(!buildMonthGrid({2024, 13}, grid));
    assert(!buildMonthGrid({2024, 1}, grid, static_cast<WeekStart>(2)));
    assert(sameDate(grid.cells[0].date, {1, 1, 1}));
    assert(buildMonthGrid({9999, 11}, grid));

    Date date{42, 4, 2};
    assert(!fromDayNumber(INT32_MIN, date) && !fromDayNumber(INT32_MAX, date));
    assert(sameDate(date, {42, 4, 2}));
    int32_t day = 123;
    assert(!toDayNumber({2100, 2, 29}, day) && day == 123);
    assert(toDayNumber({1970, 1, 1}, day) && day == 0);
    assert(toDayNumber({1, 1, 1}, day) && day == -719162);
    assert(toDayNumber({9999, 12, 31}, day) && day == 2932896);
}

void dateAndGridSweep() {
    int grids = 0;
    int32_t expected = -719162;
    for (int year = FirstYear; year <= LastYear; ++year) {
        for (int month = 1; month <= 12; ++month) {
            const YearMonth period{year, month};
            const int length = daysInMonth(period);
            for (int day = 1; day <= length; ++day) {
                const Date original{year, month, day};
                int32_t serial;
                Date roundTrip{};
                assert(toDayNumber(original, serial) && serial == expected);
                assert(fromDayNumber(serial, roundTrip) && sameDate(original, roundTrip));
                const int sinceFirst = serial + 719162;
                assert(weekday(original) == Weekday(sinceFirst % DaysPerWeek));
                ++expected;
            }
            for (const WeekStart start : {WeekStart::Monday, WeekStart::Sunday}) {
                MonthGrid grid{};
                const bool fits = buildMonthGrid(period, grid, start);
                const bool atEdge = (year == FirstYear && month == 1 && start == WeekStart::Sunday) ||
                                    (year == LastYear && month == 12);
                assert(fits == !atEdge);
                if (!fits)
                    continue;
                const auto firstWeekday = start == WeekStart::Monday ? Weekday::Monday : Weekday::Sunday;
                assert(weekday(grid.cells[0].date) == firstWeekday);
                int count = 0;
                int32_t previous = 0;
                const int32_t firstOfMonth = expected - length;
                for (int i = 0; i < GridSize; ++i) {
                    const auto &cell = grid.cells[i];
                    int32_t serial;
                    assert(toDayNumber(cell.date, serial));
                    assert(i == 0 || serial == previous + 1);
                    previous = serial;
                    const auto relation = serial < firstOfMonth ? MonthRelation::Previous
                                        : serial < expected ? MonthRelation::Current : MonthRelation::Next;
                    assert(cell.relation == relation);
                    if (cell.relation == MonthRelation::Current) {
                        assert(sameDate(cell.date, {year, month, ++count}));
                    }
                }
                assert(count == length);
                ++grids;
            }
        }
    }
    assert(expected == 2932897 && grids == 239973);
    std::printf("PASS %d consecutive civil dates, round trips and weekdays; %d complete grids\n",
                int(expected + 719162), grids);
}

void clockCompatibility() {
    assert(Sync::timestampMs("1900-02-29T00:00:00Z") == Sync::UnknownTime);
    assert(Sync::timestampMs("1970-01-01T08:00:00+08:00") == 0);
    assert(Sync::timestampMs("2000-02-29T00:00:00Z") == 951782400000LL);
    char text[16];
    Sync::beijingTime("2023-12-31T23:30:00Z", text);
    assert(std::strcmp(text, "01-01 07:30") == 0);
    Sync::beijingTime("9999-12-31T23:00:00Z", text);
    assert(std::strcmp(text, "01-01 07:00") == 0);
}
} // namespace

int main() {
    dateRules();
    monthNavigation();
    gridExamplesAndBounds();
    dateAndGridSweep();
    clockCompatibility();
    std::puts("PASS leap rules, fixed month grids, invalid inputs, year bounds and clock compatibility");
}

