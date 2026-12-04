#pragma once
#include <cstdint>
#include <cstring>
#include <rapidjson/document.h>
#include <rapidjson/stringbuffer.h>
#include <rapidjson/writer.h>

namespace BridgeClient {
struct Config {
    char ssid[33]{}, password[65]{}, host[16]{}, token[129]{}, calendar[9]{}, provider[257]{},
        place[513]{};
    uint16_t port = 8765;
    int rtcOffset = 0;
    uint32_t generation = 0;
};
static_assert(sizeof(Config) == 1032, "Preserve M6.1.2 config1 pairing layout");

namespace CalendarConfig {
template<class Store, class Print>
bool command(const rapidjson::Document &d, const Config &active, bool nvsReady,
             Store &store, Print print) {
    if (d.HasParseError() || !d.IsObject() || !d.HasMember("command")) {
        print("[CALENDAR] invalid command");
        return false;
    }
    if (d["command"] == "calendar.get" && d.MemberCount() == 1) {
        const char *source = "";
        if (active.generation) {
            if (std::memcmp(active.calendar, "computer", sizeof "computer") == 0)
                source = "computer";
            else if (std::memcmp(active.calendar, "phone", sizeof "phone") == 0)
                source = "phone";
        }
        rapidjson::StringBuffer json;
        rapidjson::Writer<rapidjson::StringBuffer> writer(json);
        writer.StartObject();
        writer.Key("paired"); writer.Bool(active.generation != 0);
        writer.Key("source"); writer.String(source);
        writer.EndObject();
        print(json.GetString());
        return false;
    }
    if (d["command"] != "calendar.set" || d.MemberCount() != 2 || !d.HasMember("source") ||
        !(d["source"] == "computer" || d["source"] == "phone" || d["source"] == "")) {
        print("[CALENDAR] invalid command or source");
        return false;
    }
    if (!active.generation || !nvsReady) {
        print("[CALENDAR] paired device with NVS required");
        return false;
    }
    const auto &source = d["source"];
    if (std::memcmp(active.calendar, source.GetString(), source.GetStringLength() + 1) == 0) {
        print("[CALENDAR] unchanged");
        return false;
    }
    Config next;
    // Copy padding too. Only the calendar bytes in the persisted blob may change.
    std::memcpy(&next, &active, sizeof next);
    std::memset(next.calendar, 0, sizeof next.calendar);
    std::memcpy(next.calendar, source.GetString(), source.GetStringLength());
    if (store.putBytes("config1", &next, sizeof next) != sizeof next) {
        print("[CALENDAR] NVS write failed");
        return false;
    }
    // The worker still reads active; the existing provisioning path reloads after restart.
    print("[CALENDAR] saved; restarting");
    return true;
}
} // namespace CalendarConfig
} // namespace BridgeClient
