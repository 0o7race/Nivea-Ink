#pragma once
#include "gregorian_calendar.h"
#include <cstdint>

namespace CalendarEvents {
constexpr int Rows = 3, MaxEvents = 100000, MaxBody = 4096, TitleBytes = 256;
constexpr uint32_t CacheAge = 24u * 60 * 60 * 1000;
enum class Status { Loading, Unconfigured, Error, Empty, Ready, Cached };

struct Request {
    int32_t first = 0, day = 0, offset = -1; // Unix civil day numbers, -1 offset means hidden.
    bool operator==(Request b) const { return first == b.first && day == b.day && offset == b.offset; }
    bool sameGrid(Request b) const { return offset >= 0 && b.offset >= 0 && first == b.first; }
};
struct Event {
    char title[TitleBytes + 1]{};
    int16_t start = -1, end = -1;
    bool allDay = false, spans = false;
};
struct Result {
    Request key;
    int64_t updatedAt = 0;
    char scope[33]{};
    Status status = Status::Loading;
    uint32_t total = 0;
    uint8_t count = 0;
    bool marks[Gregorian::GridSize]{};
    Event rows[Rows]{};
};
struct View {
    Status status;
    const Result *marks;
    const Result *list;
};

// Main-loop owned, RAM only. Keys include the exact grid, date and list page.
class Cache {
  public:
    static constexpr unsigned Slots = 4;
    void apply(const Result &result, uint32_t now) {
        lastKey = result.key;
        status = result.status;
        if (result.scope[0]) {
            bool same = true;
            for (unsigned i = 0; i < sizeof scope; ++i)
                same &= scope[i] == result.scope[i];
            if (!same || status == Status::Unconfigured || status == Status::Error) {
                for (auto &slot : slots)
                    slot.data.key.offset = -1;
                for (unsigned i = 0; i < sizeof scope; ++i)
                    scope[i] = result.scope[i];
            }
        }
        if (status != Status::Ready && status != Status::Empty && status != Status::Cached)
            return;
        int index = -1;
        for (unsigned i = 0; i < Slots; ++i)
            if (slots[i].data.key == result.key)
                index = int(i);
        if (index < 0)
            index = int(next++ % Slots);
        slots[index].data = result;
        slots[index].saved = now;
    }
    void fault(Request key) { lastKey = key; status = Status::Error; }
    void expire(uint32_t now) {
        for (auto &slot : slots)
            if (now - slot.saved >= CacheAge)
                slot.data.key.offset = -1;
    }
    View view(Request key, uint32_t now) const {
        View v{key == lastKey ? status : Status::Loading, nullptr, nullptr};
        uint32_t newest = CacheAge;
        for (const auto &slot : slots) {
            const auto age = now - slot.saved;
            if (!slot.data.key.sameGrid(key) || age >= CacheAge)
                continue;
            if (age <= newest) {
                newest = age;
                v.marks = &slot.data;
            }
            if (slot.data.key == key)
                v.list = &slot.data;
        }
        if (v.list && (v.status == Status::Error || v.status == Status::Loading))
            v.status = Status::Cached;
        if (!v.list && (v.status == Status::Ready || v.status == Status::Empty || v.status == Status::Cached))
            v.status = Status::Error;
        return v;
    }
  private:
    struct Slot { Result data; uint32_t saved = 0; };
    Slot slots[Slots]{};
    char scope[33]{};
    unsigned next = 0;
    Request lastKey;
    Status status = Status::Loading;
};
} // namespace CalendarEvents
