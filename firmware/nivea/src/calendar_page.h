#pragma once
#include "gregorian_calendar.h"
#include "calendar_events.h"

class Canvas;
struct RtcReading;

namespace CalendarPage {
struct State {
    Gregorian::YearMonth month{};
    Gregorian::Date selected{};
    Gregorian::YearMonth presented{};
    int offset = 0;
};

void reconcile(State &state, const RtcReading &rtc);
CalendarEvents::Request request(const State &state, const RtcReading &rtc);
void draw(Canvas &canvas, const State &state, const RtcReading &rtc, CalendarEvents::View view);
bool tap(State &state, int x, int y, const RtcReading &rtc, const CalendarEvents::Result *list);
bool moveEvents(State &state, int delta, const CalendarEvents::Result *list);
void remember(State &state, const RtcReading &rtc);
} // namespace CalendarPage
