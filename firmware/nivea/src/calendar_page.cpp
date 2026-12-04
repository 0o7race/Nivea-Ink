#include "calendar_page.h"
#include "layout.h"
#include "services.h"
#include <cstdio>

namespace CalendarPage {
namespace {
using namespace Gregorian;
using namespace Layout;

constexpr YearMonth FallbackMonth{2000, 1};
constexpr Box Previous = span(4, 1, Top, 44);
constexpr Box Next = span(5, 1, Top, 44);
constexpr Box Today = span(6, 2, Top, 44);
constexpr int CellWidth = Body.w / DaysPerWeek;
constexpr int CellHeight = 39;
constexpr Box Grid{Margin, 215, CellWidth * DaysPerWeek, CellHeight * GridRows};

YearMonth monthOf(Date date) { return {date.year, date.month}; }

bool sameDate(Date a, Date b) {
    return a.year == b.year && a.month == b.month && a.day == b.day;
}

YearMonth shownMonth(const State &state, Date today) {
    if (state.month.year)
        return state.month;
    return today.year ? monthOf(today) : FallbackMonth;
}

bool browsable(YearMonth month) {
    MonthGrid grid;
    return buildMonthGrid(month, grid);
}

bool adjacentMonth(YearMonth month, int delta, YearMonth &result) {
    return shiftMonth(month, delta, result) && browsable(result);
}

void text(Canvas &c, Box box, const char *label, int size, Align align = Align::Left,
          uint8_t ink = 0, bool bold = false) {
    TextStyle style;
    style.size = size;
    style.lineHeight = size + 4;
    style.align = align;
    style.ink = ink;
    style.bold = bold;
    style.tabular = true;
    c.text(box, label, style);
}

void button(Canvas &c, Box box, const char *label, bool enabled) {
    c.border(box, enabled ? 5 : 11);
    text(c, {box.x, box.y + 9, box.w, 28}, label, 19, Align::Center, enabled ? 0 : 8);
}
} // namespace

void reconcile(State &state, const RtcReading &rtc) {
    if (state.month.year)
        return;
    const auto today = Services::localDate(rtc);
    if (!today.year)
        return;
    state.month = monthOf(today);
    state.selected = today;
}

void draw(Canvas &c, const State &state, const RtcReading &rtc) {
    const auto today = Services::localDate(rtc);
    const auto month = shownMonth(state, today);
    const auto selected = state.month.year ? state.selected : today;
    YearMonth target;
    char title[40];
    std::snprintf(title, sizeof title, u8"%04d 年 %02d 月", month.year, month.month);
    text(c, span(0, 4, Top + 2, 42), title, 32, Align::Left, 0, true);
    button(c, Previous, u8"上个月", adjacentMonth(month, -1, target));
    button(c, Next, u8"下个月", adjacentMonth(month, 1, target));
    button(c, Today, u8"回到今天", today.year != 0);

    constexpr const char *weekdays[] = {u8"星期一", u8"星期二", u8"星期三", u8"星期四",
                                        u8"星期五", u8"星期六", u8"星期日"};
    for (int column = 0; column < DaysPerWeek; ++column)
        text(c, {Grid.x + column * CellWidth, 186, CellWidth, 24},
             weekdays[column], 18, Align::Center, 4, true);

    MonthGrid grid;
    if (buildMonthGrid(month, grid)) {
        for (int row = 0; row <= GridRows; ++row)
            c.fill({Grid.x, Grid.y + row * CellHeight, Grid.w, 1}, row == 0 ? 5 : 10);
        for (int i = 0; i < GridSize; ++i) {
            const auto &cell = grid.cells[i];
            const int x = Grid.x + i % DaysPerWeek * CellWidth;
            const int y = Grid.y + i / DaysPerWeek * CellHeight;
            const bool isToday = sameDate(cell.date, today);
            const bool isSelected = sameDate(cell.date, selected);
            const uint8_t ink = isSelected ? 15 : cell.relation == MonthRelation::Current ? 0 : 8;
            const Box number{x + 39, y + 3, 50, 33};
            if (isSelected)
                c.fill(number, 0);
            if (isToday) {
                c.border({x + 3, y + 3, CellWidth - 6, CellHeight - 6}, 0);
                text(c, {x + 11, y + 10, 23, 21}, u8"今", 17, Align::Left, 0, true);
            }
            char day[3];
            std::snprintf(day, sizeof day, "%d", cell.date.day);
            text(c, {number.x, number.y + 2, number.w, 30}, day, 25, Align::Center, ink, isSelected);
        }
    } else {
        text(c, {Grid.x, Grid.y + 28, Grid.w, 36}, u8"超出月份网格范围", 22);
    }

    char selection[40];
    if (selected.year) {
        std::snprintf(selection, sizeof selection, u8"已选  %04d-%02d-%02d",
                      selected.year, selected.month, selected.day);
        text(c, span(0, 4, 456, 25), selection, 19);
    }
    if (!today.year)
        text(c, span(4, 4, 456, 25), u8"时钟不可用", 19, Align::Right, 5);
}

bool tap(State &state, int x, int y, const RtcReading &rtc) {
    const auto today = Services::localDate(rtc);
    reconcile(state, rtc);
    const auto month = shownMonth(state, today);
    if (Today.contains(x, y)) {
        if (!today.year || (month.year == today.year && month.month == today.month &&
                            sameDate(state.selected, today)))
            return false;
        state.month = monthOf(today);
        state.selected = today;
        return true;
    }
    const int delta = Previous.contains(x, y) ? -1 : Next.contains(x, y) ? 1 : 0;
    if (delta) {
        YearMonth target;
        if (!adjacentMonth(month, delta, target))
            return false;
        state.month = target;
        return true;
    }

    // Interpret grid taps against the visible frame while the next frame is pending.
    const auto visible = state.presented.year ? state.presented : month;
    MonthGrid grid;
    if (!Grid.contains(x, y) || !buildMonthGrid(visible, grid))
        return false;
    const auto &cell = grid.cells[(y - Grid.y) / CellHeight * DaysPerWeek + (x - Grid.x) / CellWidth];
    auto target = visible;
    if (cell.relation != MonthRelation::Current && browsable(monthOf(cell.date)))
        target = monthOf(cell.date);
    if (sameDate(state.selected, cell.date) && target.year == month.year && target.month == month.month)
        return false;
    state.month = target;
    state.selected = cell.date;
    return true;
}

void remember(State &state, const RtcReading &rtc) {
    state.presented = shownMonth(state, Services::localDate(rtc));
}
} // namespace CalendarPage
