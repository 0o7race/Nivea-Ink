#pragma once
#include "receiver.h"
namespace BridgeClient {
inline bool healthy(const char *body, size_t length) {
    if (!body || length > 512)
        return false;
    rapidjson::Document json;
    json.Parse<rapidjson::kParseValidateEncodingFlag | rapidjson::kParseIterativeFlag>(body,
                                                                                       length);
    return !json.HasParseError() && json.IsObject() && json.HasMember("mode") &&
           json["mode"] == "live" && json.HasMember("version") && json["version"].IsString();
}
// A bad module reply affects only its own candidate. A failed credential or lost
// Wi-Fi connection applies to the entire session and is retried with backoff.
template <class Enabled, class Fetch, class Connected>
int pollModules(Enabled enabled, Fetch fetch, Connected connected) {
    const Sync::Slot order[] = {Sync::Quota,      Sync::Feed,    Sync::ComputerMusic, Sync::Usage,
                                Sync::PhoneMusic, Sync::Weather, Sync::Calendar, Sync::GitHub, Sync::News};
    for (auto slot : order) {
        if (!connected())
            return -1;
        if (enabled(slot) && fetch(slot) == 401)
            return 401;
    }
    return connected() ? 200 : -1;
}
} // namespace BridgeClient
