#include <Arduino.h>
#include <esp_heap_caps.h>
#include "application.h"
#include "display.h"
#include "input.h"
#include "bridge_client.h"
#include "clock_format.h"

namespace {
Display display;
Navigation navigation;
GestureReader gestures;
RefreshGate refresh;
ProductData state;
Focus::Timer focus(Focus::save);
Focus::View presentedFocus;
bool focusPresented = false;
int64_t focusWallAnchor = Focus::NoWall;
uint32_t focusWallTick = 0;
bool displayReady = false;
uint32_t lastClockRead = 0, visibleRevision = 0;
Page visiblePage = Page::Count;

int64_t focusWall(uint32_t now) {
    return focusWallAnchor == Focus::NoWall ? Focus::NoWall : focusWallAnchor + (now - focusWallTick);
}
void syncFocusClock(uint32_t now) {
    // Local civil milliseconds for daily buckets. PCF8563 has one-second resolution.
    const auto sampled = Sync::rtcUtc(state.rtc, 0);
    const auto previous = focusWall(now);
    focusWallAnchor = sampled != Focus::NoWall && previous != Focus::NoWall &&
                          sampled <= previous && previous - sampled < 1000 ? previous : sampled;
    focusWallTick = now;
}
void publishFocus() {
    const auto next = focus.view();
    // The daily total joins the next countdown refresh when its minute offset differs.
    if (!next.sameRefreshState(state.focus))
        state.changed(Page::Focus);
    state.focus = next;
}

bool sameRtcDate(const RtcReading &a, const RtcReading &b) {
    return a.valid == b.valid && (!a.valid ||
           (a.year == b.year && a.month == b.month && a.day == b.day));
}
bool sameMinute(const RtcReading &a, const RtcReading &b) {
    return sameRtcDate(a, b) && (!a.valid || (a.hour == b.hour && a.minute == b.minute));
}
void readClock(uint32_t now) {
    const auto next = Services::readRtc();
    if (!sameMinute(state.rtc, next)) {
        state.changed(Page::Today);
        state.changed(Page::Device);
    }
    if (state.rtc.valid != next.valid)
        state.changed(Page::Hardware);
    if (!sameRtcDate(state.rtc, next)) {
        state.changed(Page::Calendar);
        state.changed(Page::Focus);
    }
    state.rtc = next;
    lastClockRead = now;
}
void input(const InputEvent &event, uint32_t now) {
    if (event.kind == InputKind::UserPressed) {
        gestures.cancel();
        navigation.advanceSection();
        state.record(Routes[int(navigation.page)].name);
        refresh.request();
        return;
    }
    const auto &pt = event.points[0];
    Gesture gesture = gestures.sample(event.count, pt.x, pt.y, now);
    if (navigation.page == Page::Focus && gesture.kind == GestureKind::Tap) {
        if (focusPresented && presentedFocus.sameControls(state.focus)) {
            const auto command = focusAction(gesture, presentedFocus);
            if (command != Focus::Command::None) {
                focus.command(command, now, focusWall(now));
                publishFocus();
            }
        }
        return;
    }
    const auto previousPage = navigation.page;
    if (interact(navigation, gesture, state)) {
        if (previousPage != navigation.page)
            state.record(Routes[int(navigation.page)].name);
        refresh.request();
    }
}
uint64_t renderFrame() {
    display.clearFrame();
    auto canvas = display.canvas();
    drawPage(canvas, navigation, state);
    uint64_t fingerprint = 14695981039346656037ULL;
    for (size_t i = 0; i < Display::FrameBytes; ++i)
        fingerprint = (fingerprint ^ display.pixels()[i]) * 1099511628211ULL;
    return fingerprint;
}
void present(uint32_t now) {
    const uint32_t version = state.revision[int(navigation.page)];
    if (visibleRevision != version)
        refresh.request();
    if (!displayReady || !refresh.due(now))
        return;
    if (navigation.page == Page::Device || navigation.page == Page::Maintenance) {
        BridgeClient::sampleDiagnostics(state);
        state.memorySampled = true;
        state.internalMin = heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
        state.spiramMin = heap_caps_get_minimum_free_size(MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
        state.internalBlock = heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
        state.spiramBlock = heap_caps_get_largest_free_block(MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
        state.internalFree = heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
        state.spiramFree = heap_caps_get_free_size(MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    }
    reconcileDetails(navigation, state);
    static uint64_t lastFrame = 0;
    auto fingerprint = renderFrame();
    const bool overviewUpdate = navigation.page == Page::Overview &&
                                (visiblePage != Page::Overview || visibleRevision != version);
    // Compare with the currently displayed portrait first, so rotation never creates a refresh.
    if (state.refreshes && lastFrame != fingerprint && overviewUpdate &&
        state.art && state.art->alternates && state.art->alternateCount) {
        state.portraitIndex = state.portraitIndex < state.art->alternateCount ? state.portraitIndex + 1 : 0;
        fingerprint = renderFrame();
    }
    const bool different = !state.refreshes || lastFrame != fingerprint;
    lastFrame = fingerprint;
    visiblePage = navigation.page;
    visibleRevision = version;
    refresh.finished(millis());
    if (!different) {
        rememberPresentedRows(navigation, state);
        focusPresented = navigation.page == Page::Focus;
        if (focusPresented)
            presentedFocus = state.focus;
        return;
    }
    if (!display.refresh()) {
        BridgeClient::recordDisplayFault(state);
        displayReady = false;
        state.record("Display pipeline stopped");
        Serial.println("[DISPLAY] refresh failed; display disabled");
        return;
    }
    refresh.finished(millis());
    ++state.refreshes;
    rememberPresentedRows(navigation, state);
    focusPresented = navigation.page == Page::Focus;
    if (focusPresented)
        presentedFocus = state.focus;
    Serial.printf("[PAGE] %s / refresh %u\n", Routes[int(navigation.page)].name, state.refreshes);
}
} // namespace
ProductData &Application::data() { return state; }
void setup() {
    Serial.begin(115200);
    BridgeClient::loadDisplayFaults(state);
    displayReady = display.begin();
    if (!displayReady) BridgeClient::recordDisplayFault(state);
    state.busReady = Services::begin();
    state.touchReady =
        Input::begin(Services::bus(), state.busReady, Display::Width, Display::Height);
    state.art = &localArt();
    state.record("Firmware V0.1 started");
    state.record(displayReady ? "Display initialized" : "Display allocation failed");
    state.record(state.touchReady ? "GT911 initialized" : "Touch unavailable");
    const auto now = millis();
    readClock(now);
    syncFocusClock(now);
    Focus::Record record;
    const auto stored = Focus::load(record);
    focus.restore(stored, record, now, focusWall(now));
    publishFocus();
    state.record(state.rtc.valid ? "RTC time valid" : "RTC time unavailable");
    BridgeClient::begin(state);
    present(millis());
}
void loop() {
    const auto now = millis();
    focus.tick(now, focusWall(now));
    if (now - lastClockRead >= 1000) {
        readClock(now);
        syncFocusClock(now);
        focus.tick(now, focusWall(now));
    }
    publishFocus();
    InputEvent event;
    if (Input::poll(event))
        input(event, now);
    BridgeClient::poll(state, now);
    BridgeClient::pollCalendar(state, navigation, now);
    present(now);
    delay(1);
}
