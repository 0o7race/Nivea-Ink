#include "services.h"

#include <Arduino.h>
#include <SensorPCF8563.hpp>
#include <Wire.h>
#include <utilities.h>

namespace {
constexpr unsigned RtcAddress = 0x51;
SensorPCF8563 rtc;
bool rtcReady = false;
}

bool Services::begin()
{
    const bool busReady = Wire.begin(BOARD_SDA, BOARD_SCL);
    rtcReady = busReady && rtc.begin(Wire);
    Serial.printf("[I2C] %s; [RTC] %s\n",
                  busReady ? "ready" : "unavailable", rtcReady ? "ready" : "unavailable");
    return busReady;
}

TwoWire &Services::bus()
{
    return Wire;
}

bool Services::responds(TwoWire &wire, unsigned address)
{
    wire.beginTransmission(static_cast<uint8_t>(address));
    return wire.endTransmission() == 0;
}

RtcReading Services::readRtc()
{
    if (!rtcReady || !responds(Wire, RtcAddress) || !rtc.isClockIntegrityGuaranteed()) {
        return {};
    }

    const auto time = rtc.getDateTime();
    RtcReading reading;
    reading.year = time.getYear();
    reading.month = time.getMonth();
    reading.day = time.getDay();
    reading.hour = time.getHour();
    reading.minute = time.getMinute();
    reading.second = time.getSecond();
    reading.valid = time.getDay() >= 1 && time.getDay() <= 31 &&
                    time.getMonth() >= 1 && time.getMonth() <= 12 &&
                    reading.hour < 24 && reading.minute < 60 && reading.second < 60;
    return reading;
}