#pragma once
#include "gregorian_calendar.h"

class Canvas;
struct RtcReading;

namespace CalendarPage {
struct State {
    Gregorian::YearMonth month{};
    Gregorian::Date selected{};
    Gregorian::YearMonth presented{};
};

void reconcile(State &state, const RtcReading &rtc);
void draw(Canvas &canvas, const State &state, const RtcReading &rtc);
bool tap(State &state, int x, int y, const RtcReading &rtc);
void remember(State &state, const RtcReading &rtc);
} // namespace CalendarPage
