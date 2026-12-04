#pragma once
#include "pairing_config.h"
#include "weather_config.h"
#include <array>
#include <cassert>
#include <cstddef>
#include <cstdio>
#include <cstring>
#include <string>

inline void calendarConfigTests() {
    using BridgeClient::Config;
    using BridgeClient::CalendarConfig::command;
    static_assert(offsetof(Config, calendar) == 243, "calendar config1 offset");
    static_assert(offsetof(Config, generation) == 1028, "generation config1 offset");

    struct MemoryNvs {
        std::array<unsigned char, sizeof(Config)> config{};
        WeatherConfig::Record weather{};
        unsigned writes = 0;
        bool fail = false;
        size_t putBytes(const char *key, const void *data, size_t n) {
            assert(std::strcmp(key, "config1") == 0 && n == config.size());
            ++writes;
            if (fail) return 0;
            std::memcpy(config.data(), data, n);
            return n;
        }
    } store;
    Config active;
    std::strcpy(active.ssid, "fixture network");
    std::strcpy(active.password, "fixture password");
    std::strcpy(active.host, "192.168.1.10");
    std::strcpy(active.token, "fixture-bearer-material");
    std::strcpy(active.provider, "Open-Meteo");
    std::strcpy(active.place, "Fixture City");
    active.port = 18765;
    active.rtcOffset = 480;
    active.generation = 0x34561234;
    store.weather.pairing = active.generation;
    store.weather.revision = 4;
    store.weather.follow = 1;
    std::strcpy(store.weather.provider, "Open-Meteo");
    std::array<unsigned char, sizeof(store.weather)> weatherBefore{};
    std::memcpy(weatherBefore.data(), &store.weather, weatherBefore.size());

    // Simulate a legacy blob with nonzero padding between aligned fields.
    auto bytes = reinterpret_cast<unsigned char *>(&active);
    for (size_t i = offsetof(Config, place) + sizeof active.place; i < offsetof(Config, port); ++i)
        bytes[i] = 0xa5;
    for (size_t i = offsetof(Config, port) + sizeof active.port; i < offsetof(Config, rtcOffset); ++i)
        bytes[i] = 0x5a;
    std::memcpy(store.config.data(), &active, sizeof active);

    auto run = [&](const char *json, const Config &config, bool ready = true) {
        rapidjson::Document d;
        d.Parse<rapidjson::kParseValidateEncodingFlag | rapidjson::kParseIterativeFlag>(json);
        std::string response;
        bool restart = command(d, config, ready, store, [&](const char *line) { response = line; });
        return std::make_pair(restart, response);
    };
    const char *get = R"({"command":"calendar.get"})";
    for (const char *source : {"computer", "phone", ""}) {
        std::string set = std::string(R"({"command":"calendar.set","source":")") + source + R"("})";
        const auto before = store.config;
        auto written = run(set.c_str(), active);
        assert(written.first && written.second == "[CALENDAR] saved; restarting");
        assert(std::memcmp(&active, before.data(), before.size()) == 0);
        constexpr auto offset = offsetof(Config, calendar);
        for (size_t i = 0; i < before.size(); ++i)
            if (i < offset || i >= offset + sizeof active.calendar)
                assert(before[i] == store.config[i]);
        std::memcpy(&active, store.config.data(), sizeof active);
        assert(std::strcmp(active.calendar, source) == 0 && active.generation == 0x34561234);
        const unsigned writes = store.writes;
        const auto queried = run(get, active);
        assert(!queried.first && queried.second == std::string(R"({"paired":true,"source":")") + source + R"("})");
        const auto same = run(set.c_str(), active);
        assert(!same.first && same.second == "[CALENDAR] unchanged" && store.writes == writes);
    }
    const Config unpaired;
    assert(run(get, unpaired) == std::make_pair(false, std::string(R"({"paired":false,"source":""})")));
    const auto beforeFailure = store.config;
    unsigned writes = store.writes;
    const char *setComputer = R"({"command":"calendar.set","source":"computer"})";
    for (auto result : {run(setComputer, unpaired), run(setComputer, active, false)})
        assert(!result.first && result.second == "[CALENDAR] paired device with NVS required");

    for (auto invalid : {R"({"command":"calendar.set"})",
                         R"({"command":"calendar.set","source":2})",
                         R"({"command":"calendar.set","source":null})",
                         R"({"command":"calendar.set","source":"local"})",
                         R"({"command":"calendar.set","source":"computer "})",
                         R"({"command":"calendar.set","source":"computer\u0000x"})",
                         R"({"command":"calendar.set","source":"computer","extra":false})",
                         R"({"command":"calendar.set","source\u0000":"computer"})",
                         R"({"command":"calendar.set","command":"calendar.get"})",
                         R"({"command":"calendar.get","source":""})"}) {
        auto rejected = run(invalid, active);
        assert(!rejected.first && rejected.second == "[CALENDAR] invalid command or source");
    }
    assert(store.writes == writes && store.config == beforeFailure);
    store.fail = true;
    const auto failed = run(setComputer, active);
    assert(!failed.first && failed.second == "[CALENDAR] NVS write failed");
    assert(store.writes == writes + 1 && store.config == beforeFailure);
    assert(std::memcmp(&active, beforeFailure.data(), beforeFailure.size()) == 0);
    assert(std::memcmp(&store.weather, weatherBefore.data(), weatherBefore.size()) == 0);
    assert(WeatherConfig::applies(store.weather, active.generation));
    std::puts("PASS Calendar serial responses, config1 byte preservation, unchanged generation and weather1, failed write");
}
