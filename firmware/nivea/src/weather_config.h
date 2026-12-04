#pragma once
#include <rapidjson/document.h>
#include <rapidjson/memorystream.h>
#include <cstring>
#include <cstdint>

namespace WeatherConfig {
// A single NVS blob per device. No changes to the legacy pairing blob.
struct Record {
    uint32_t pairing = 0, revision = 0;
    uint8_t follow = 0;
    char provider[257]{}, place[513]{};
};

inline bool visibleLabel(const char *s, size_t n, unsigned limit) {
    rapidjson::MemoryStream stream(s, n);
    bool visible = false;
    unsigned count = 0;
    while (stream.Tell() < n) {
        unsigned cp;
        if (!rapidjson::UTF8<>::Decode(stream, &cp) || ++count > limit ||
            cp < 32 || (cp >= 127 && cp <= 159) || (cp >= 0xd800 && cp <= 0xdfff))
            return false;
        bool space = cp == 32 || cp == 0xa0 || cp == 0x1680 || (cp >= 0x2000 && cp <= 0x200a) ||
                     cp == 0x2028 || cp == 0x2029 || cp == 0x202f || cp == 0x205f || cp == 0x3000;
        visible |= !space;
    }
    return visible;
}

inline bool applies(const Record &r, uint32_t pairing) {
    if (!pairing || pairing != r.pairing || !r.revision || r.follow > 1 ||
        !memchr(r.provider, 0, sizeof r.provider) || !memchr(r.place, 0, sizeof r.place))
        return false;
    if (!r.provider[0])
        return !r.follow && !r.place[0];
    return visibleLabel(r.provider, strlen(r.provider), 64) &&
           (r.follow ? !r.place[0] : visibleLabel(r.place, strlen(r.place), 128));
}

template<class Store>
void load(Store &store, uint32_t pairing, const char *provider, const char *place, Record &record) {
    if (store.getBytesLength("weather1") == sizeof record &&
        store.getBytes("weather1", &record, sizeof record) == sizeof record && applies(record, pairing))
        return;
    record = Record{};
    strcpy(record.provider, provider);
    strcpy(record.place, place);
}

template<size_t N>
bool copyLabel(const rapidjson::Value &v, char (&out)[N], unsigned limit) {
    if (!v.IsString() || v.GetStringLength() >= N || !visibleLabel(v.GetString(), v.GetStringLength(), limit))
        return false;
    memcpy(out, v.GetString(), v.GetStringLength() + 1);
    return true;
}

enum class Change { Invalid, Same, Save };
inline Change prepare(const rapidjson::Document &d, const Record &active, uint32_t pairing,
                      const char *originalProvider, const char *originalPlace, Record &next) {
    if (!pairing || !d.HasMember("mode"))
        return Change::Invalid;
    next = Record{};
    next.pairing = pairing;
    if (d["mode"] == "follow_bridge") {
        if (d.MemberCount() != 3 || !d.HasMember("provider") || !copyLabel(d["provider"], next.provider, 64))
            return Change::Invalid;
        next.follow = 1;
    } else if (d["mode"] == "fixed") {
        if (d.MemberCount() == 2) {
            strcpy(next.provider, originalProvider);
            strcpy(next.place, originalPlace);
        } else if (d.MemberCount() != 4 || !d.HasMember("provider") || !d.HasMember("place") ||
                   !copyLabel(d["provider"], next.provider, 64) || !copyLabel(d["place"], next.place, 128))
            return Change::Invalid;
    } else {
        return Change::Invalid;
    }
    if (active.follow == next.follow && !strcmp(active.provider,next.provider) && !strcmp(active.place,next.place))
        return Change::Same;
    next.revision = active.revision + 1;
    return next.revision ? Change::Save : Change::Invalid;
}
template<class Store>
Change save(Store &store, const rapidjson::Document &command, const Record &active, uint32_t pairing,
            const char *originalProvider, const char *originalPlace) {
    Record next{};
    Change action = prepare(command, active, pairing, originalProvider, originalPlace, next);
    if (action == Change::Save && store.putBytes("weather1", &next, sizeof next) != sizeof next)
        return Change::Invalid;
    return action;
}
}
