#include "bridge_http.h"
#include "calendar_range.h"
#include "layout.h"
#include "pages.h"
#include <cassert>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>

using namespace CalendarEvents;

struct Replay {
    std::string bytes;
    size_t cursor = 0;
    int available() const { return int(std::min(size_t(11), bytes.size() - cursor)); }
    bool connected() const { return cursor < bytes.size(); }
    int read() { return connected() ? uint8_t(bytes[cursor++]) : -1; }
    int read(uint8_t *dest, int size) {
        const int n = std::min(size, available());
        std::memcpy(dest, bytes.data() + cursor, n);
        cursor += unsigned(n);
        return n;
    }
};
struct Reply {
    char *body = nullptr;
    int size = 0;
    bool online = false, stale = false;
};

void save(const std::string &path, const Canvas &canvas) {
    std::ofstream pgm(path, std::ios::binary);
    pgm << "P5\n960 540\n255\n";
    for (int y = 0; y < Canvas::Height; ++y)
        for (int x = 0; x < Canvas::Width; ++x)
            pgm.put(char(canvas.sample(x, y) * 17));
    assert(pgm.good());
}

int main(int argc, char **argv) {
    assert(argc == 3);
    const std::string fixtures = argv[1], output = argv[2];
    const auto read = [&](const char *name, Request key) {
        std::ifstream f(fixtures + "/" + name + ".http", std::ios::binary);
        assert(f.good());
        Replay socket{{std::istreambuf_iterator<char>(f), {}}};
        uint32_t now = 0;
        Reply reply;
        const auto result = BridgeClient::readResponse(
            socket, reply, [&] { return now; }, [&](unsigned n) { now += n; },
            [](int n) { return static_cast<char *>(std::malloc(n + 1)); }, MaxBody, true);
        assert(result == 200);
        Result decoded{};
        assert(readRange(reply.body, reply.size, key, decoded));
        Result invalid{};
        auto wrongKey = key;
        ++wrongKey.day;
        assert(!readRange(reply.body, reply.size, wrongKey, invalid));
        assert(!readRange(reply.body, reply.size - 1, key, invalid));
        reply.body[0] = 0;
        assert(!readRange(reply.body, reply.size, key, invalid));
        std::free(reply.body);
        return decoded;
    };
    Navigation nav;
    ProductData ui;
    ui.rtc.valid = true;
    ui.rtc.year = 2026;
    ui.rtc.month = 1;
    ui.rtc.day = 1;
    nav.open(Page::Calendar);
    reconcileDetails(nav, ui);
    auto key = [&] { return CalendarPage::request(nav.calendar, ui.rtc); };
    const auto original = key();
    Cache cache;
    ui.calendarEvents = &cache;
    ui.calendarEventsConfigured = true;
    uint32_t ticks = 0;
    std::vector<uint8_t> pixels(Canvas::FrameBytes);
    Canvas canvas(pixels.data());
    const auto render = [&](const char *name) {
        std::fill(pixels.begin(), pixels.end(), 255);
        drawPage(canvas, nav, ui);
        rememberPresentedRows(nav, ui);
        save(output + "/" + name + ".pgm", canvas);
    };
    const auto ingest = [&](const char *name, Request request, Status expected) {
        const auto response = read(name, request);
        assert(response.status == expected);
        ui.calendarNow = ++ticks;
        cache.apply(response, ticks);
        assert(cache.view(request, ticks).status == expected);
        return response;
    };
    ingest("unconfigured", key(), Status::Unconfigured);
    render("calendar-unconfigured");
    ingest("error", key(), Status::Error);
    render("calendar-error");
    const auto ready = ingest("ready", key(), Status::Ready);
    assert(ready.total == 5 && ready.count == 3 && ready.rows[0].allDay && ready.rows[0].spans);
    assert(ready.rows[1].start == -1 && ready.rows[1].end == 60);
    assert(std::string(ready.rows[2].title).find(u8"…") != std::string::npos);
    render("calendar-multi");
    assert(canvas.sample(32 + 3 * 80 + 65, 215 + 17) == 0);
    assert(canvas.sample(32 + 4 * 80 + 65, 215 + 17) == 15);
    assert(canvas.sample(32 + 6 * 80 + 65, 215 + 5 * 39 + 17) == 0);
    const auto click = [&](int x, int y) { return interact(nav, {GestureKind::Tap, x, y}, ui); };
    assert(click(890, 462) && key().offset == 3);
    assert(cache.view(key(), ticks).marks && !cache.view(key(), ticks).list);
    const auto more = ingest("page2", key(), Status::Ready);
    assert(more.count == 2 && more.rows[1].end == 1440);
    render("calendar-page-two");
    assert(!click(890, 462));
    assert(interact(nav, {GestureKind::Down, 800, 295}, ui) && key() == original);
    ingest("cached", key(), Status::Cached);
    render("calendar-cached");
    cache.fault(key());
    assert(cache.view(key(), ticks).status == Status::Cached);
    assert(cache.view(key(), ticks + CacheAge).status == Status::Error);

    assert(click(32 + 4 * 80 + 40, 225) && key().day == original.day + 1 && key().offset == 0);
    ingest("empty", key(), Status::Empty);
    render("calendar-empty");
    assert(click(800, 150) && key() == original);
    assert(interact(nav, {GestureKind::Right, 250, 250}, ui) && nav.page == Page::Today);
    assert(interact(nav, {GestureKind::Left, 250, 250}, ui) && key() == original);
    // The final grid cell belongs to February. Tapping it switches the 42-cell range.
    render("calendar-return");
    assert(click(32 + 6 * 80 + 40, 215 + 5 * 39 + 15) && nav.calendar.month.month == 2);
    assert(key().day == original.first + 41 && key().first != original.first);
    assert(!cache.view(key(), ticks).list && !cache.view(key(), ticks).marks);
    for (uint32_t cp : U"请选择日期正在读取失败电脑未配置暂无已同步缓存当有跨全天后续组此") {
        Glyph glyph;
        assert(!cp || ProductFont.lookup(cp, glyph));
    }
    assert(click(630, 150) && nav.calendar.month.month == 3);
    assert(click(800, 150) && key() == original);

    Result removed = ready;
    removed.status = Status::Unconfigured;
    std::memset(removed.scope, '0', 32);
    cache.apply(removed, ++ticks);
    assert(cache.view(key(), ticks).status == Status::Unconfigured);
    assert(!cache.view(key(), ticks).list && !cache.view(key(), ticks).marks);
    std::printf("PASS actual HTTP wire, malformed/range isolation, cache age/scope, grid, paging, TODAY return and 960x540 frames. Cache sizeof=%zu Result=%zu\n",
                sizeof(Cache), sizeof(Result));
}
