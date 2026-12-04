#include <Arduino.h>
#include <esp_heap_caps.h>
#include "application.h"
#include "display.h"
#include "input.h"
#include "bridge_client.h"

namespace {
Display display;
Navigation navigation;
GestureReader gestures;
RefreshGate refresh;
ProductData state;
bool displayReady = false;
uint32_t lastClockRead = 0, visibleRevision = 0;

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
    if (!sameRtcDate(state.rtc, next))
        state.changed(Page::Calendar);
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
    const auto previousPage = navigation.page;
    if (interact(navigation, gesture, state)) {
        if (previousPage != navigation.page)
            state.record(Routes[int(navigation.page)].name);
        refresh.request();
    }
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
    display.clearFrame();
    auto canvas = display.canvas();
    reconcileDetails(navigation, state);
    drawPage(canvas, navigation, state);
    uint64_t fingerprint = 14695981039346656037ULL;
    for (size_t i = 0; i < Display::FrameBytes; ++i)
        fingerprint = (fingerprint ^ display.pixels()[i]) * 1099511628211ULL;
    static uint64_t lastFrame = 0;
    bool different = !state.refreshes || lastFrame != fingerprint;
    lastFrame = fingerprint;
    visibleRevision = version;
    refresh.finished(millis());
    if (!different) {
        rememberPresentedRows(navigation, state);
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
    readClock(millis());
    state.record(state.rtc.valid ? "RTC time valid" : "RTC time unavailable");
    BridgeClient::begin(state);
    present(millis());
}
void loop() {
    const auto now = millis();
    if (now - lastClockRead >= 1000)
        readClock(now);
    InputEvent event;
    if (Input::poll(event))
        input(event, now);
    BridgeClient::poll(state, now);
    BridgeClient::pollCalendar(state, navigation, now);
    present(now);
    delay(1);
}
