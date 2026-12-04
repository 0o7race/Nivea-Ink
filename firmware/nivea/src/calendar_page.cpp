#include "calendar_page.h"
#include "layout.h"
#include "services.h"
#include <algorithm>
#include <cstdio>

namespace CalendarPage {
namespace {
using namespace Gregorian;
using namespace Layout;

constexpr YearMonth FallbackMonth{2000, 1};
constexpr Box Previous = span(4, 1, Top, 44);
constexpr Box Next = span(5, 1, Top, 44);
constexpr Box Today = span(6, 2, Top, 44);
constexpr int CellWidth = 80;
constexpr int CellHeight = 39;
constexpr Box Grid{Margin, 215, CellWidth * DaysPerWeek, CellHeight * GridRows};
constexpr int EventX = 620, EventWidth = 308;
constexpr Box PrevEvents{EventX, 444, 75, 35};
constexpr Box NextEvents{EventX + EventWidth - 75, 444, 75, 35};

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

void eventPanel(Canvas &c, CalendarEvents::View view, Date selected) {
    using CalendarEvents::Status;
    c.fill({604, 184, 1, 294}, 8);
    char line[64];
    if (selected.year) {
        std::snprintf(line, sizeof line, u8"日程  %04d-%02d-%02d", selected.year, selected.month, selected.day);
        text(c, {EventX, 184, EventWidth, 27}, line, 21, Align::Left, 0, true);
    } else {
        text(c, {EventX, 184, EventWidth, 27}, u8"请选择日期", 20);
        return;
    }
    const char *status = u8"正在读取日程";
    switch (view.status) {
    case Status::Unconfigured: status = u8"电脑日历未配置"; break;
    case Status::Error: status = u8"日程读取失败"; break;
    case Status::Empty: status = u8"当日暂无日程"; break;
    case Status::Ready: status = u8"日程已同步"; break;
    case Status::Cached: status = u8"缓存日程"; break;
    case Status::Loading: break;
    }
    text(c, {EventX, 213, EventWidth, 23}, status, 16, Align::Left, 5);
    const auto *list = view.list;
    if (!list)
        return;
    if (!list->total && view.status == Status::Cached)
        text(c, {EventX, 246, EventWidth, 26}, u8"缓存中当日无日程", 18);
    for (unsigned i = 0; i < list->count; ++i) {
        const auto &event = list->rows[i];
        const int y = 240 + int(i) * 64;
        c.fill({EventX, y, EventWidth, 1}, 9);
        if (event.allDay)
            text(c, {EventX, y + 4, EventWidth, 20}, event.spans ? u8"全天 · 跨日" : u8"全天", 15);
        else {
            char a[16], b[16];
            const auto minuteText = [](int minute, char (&out)[16], const char *missing) {
                if (minute < 0)
                    std::snprintf(out, sizeof out, "%s", missing);
                else
                    std::snprintf(out, sizeof out, "%02d:%02d", minute / 60, minute % 60);
            };
            minuteText(event.start, a, u8"前日");
            minuteText(event.end, b, u8"后续");
            std::snprintf(line, sizeof line, "%s – %s%s", a, b, event.spans ? u8" · 跨日" : "");
            text(c, {EventX, y + 4, EventWidth, 20}, line, 15);
        }
        TextStyle style;
        style.size = 18;
        style.lineHeight = 20;
        style.wrap = true;
        style.ellipsize = true;
        c.text({EventX, y + 23, EventWidth, 40}, event.title, style);
    }
    if (!list->total && !list->key.offset)
        return;
    const auto offset = unsigned(list->key.offset);
    const auto shown = offset + list->count;
    if (list->count) {
        std::snprintf(line, sizeof line, "%u–%u / %u", offset + 1, shown, unsigned(list->total));
        text(c, {EventX, 435, EventWidth, 24}, line, 16, Align::Center);
    } else
        text(c, {EventX, 260, EventWidth, 27}, u8"此组已无日程", 18);
    if (offset)
        button(c, PrevEvents, u8"上一组", true);
    if (shown < list->total)
        button(c, NextEvents, u8"下一组", true);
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

CalendarEvents::Request request(const State &state, const RtcReading &rtc) {
    const auto today = Services::localDate(rtc);
    const auto selected = state.month.year ? state.selected : today;
    MonthGrid grid;
    CalendarEvents::Request query;
    if (buildMonthGrid(shownMonth(state, today), grid) && toDayNumber(grid.cells[0].date, query.first) &&
        toDayNumber(selected, query.day) && query.day >= query.first && query.day < query.first + GridSize)
        query.offset = state.offset;
    return query;
}

void draw(Canvas &c, const State &state, const RtcReading &rtc, CalendarEvents::View view) {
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
            const Box number{x + 23, y + 3, 38, 33};
            if (isSelected)
                c.fill(number, 0);
            if (isToday) {
                c.border({x + 3, y + 3, CellWidth - 6, CellHeight - 6}, 0);
                text(c, {x + 6, y + 11, 16, 19}, u8"今", 14, Align::Left, 0, true);
            }
            char day[3];
            std::snprintf(day, sizeof day, "%d", cell.date.day);
            text(c, {number.x, number.y + 2, number.w, 30}, day, 25, Align::Center, ink, isSelected);
            if (view.marks && view.marks->marks[i])
                c.fill({x + 64, y + 16, 7, 7}, 0);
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
        text(c, {Margin + 285, 456, 275, 25}, u8"时钟不可用", 19, Align::Right, 5);
    eventPanel(c, view, selected);
}

bool moveEvents(State &state, int delta, const CalendarEvents::Result *list) {
    if (!list || list->key.offset != state.offset)
        return false;
    const int next = state.offset + delta * CalendarEvents::Rows;
    if (next < 0 || (delta > 0 && next >= int(list->total)))
        return false;
    state.offset = next;
    return true;
}

bool tap(State &state, int x, int y, const RtcReading &rtc, const CalendarEvents::Result *list) {
    const auto today = Services::localDate(rtc);
    reconcile(state, rtc);
    const auto month = shownMonth(state, today);
    if (Today.contains(x, y)) {
        if (!today.year || (month.year == today.year && month.month == today.month &&
                            sameDate(state.selected, today) && !state.offset))
            return false;
        state.month = monthOf(today);
        state.selected = today;
        state.offset = 0;
        return true;
    }
    const int delta = Previous.contains(x, y) ? -1 : Next.contains(x, y) ? 1 : 0;
    if (delta) {
        YearMonth target;
        if (!adjacentMonth(month, delta, target))
            return false;
        state.month = target;
        state.selected = {target.year, target.month, std::min(
            state.selected.day ? state.selected.day : 1, daysInMonth(target))};
        state.offset = 0;
        return true;
    }
    if (PrevEvents.contains(x, y) || NextEvents.contains(x, y))
        return moveEvents(state, PrevEvents.contains(x, y) ? -1 : 1, list);

    // Interpret grid taps against the visible frame while the next frame is pending.
    const auto visible = state.presented.year ? state.presented : month;
    MonthGrid grid;
    if (!Grid.contains(x, y) || !buildMonthGrid(visible, grid))
        return false;
    const auto &cell = grid.cells[(y - Grid.y) / CellHeight * DaysPerWeek + (x - Grid.x) / CellWidth];
    auto target = visible;
    if (cell.relation != MonthRelation::Current && browsable(monthOf(cell.date)))
        target = monthOf(cell.date);
    if (sameDate(state.selected, cell.date) && target.year == month.year && target.month == month.month &&
        !state.offset)
        return false;
    state.month = target;
    state.selected = cell.date;
    state.offset = 0;
    return true;
}

void remember(State &state, const RtcReading &rtc) {
    state.presented = shownMonth(state, Services::localDate(rtc));
}
} // namespace CalendarPage
