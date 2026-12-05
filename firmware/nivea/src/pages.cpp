#include "clock_format.h"
#include "pages.h"
#include "layout.h"
#include <algorithm>
#include <cstdio>
#include <cstring>

namespace {
using namespace Layout;
const char *const titles[] = {
    u8"工作概览", u8"Codex 消息", u8"音乐详情", u8"GitHub 仓库", u8"今日", u8"万年历", u8"妮薇娅",
    u8"专注", u8"新闻", u8"设备状态", u8"连接管理", u8"硬件管理", u8"显示设置", u8"系统维护"
};
static_assert(sizeof(titles) / sizeof(*titles) == int(Page::Count), "Missing page title");
const char *sectionName(Section section) {
    switch (section) {
    case Section::Work: return "WORK";
    case Section::Life: return "LIFE";
    case Section::System: return "SYSTEM";
    }
    return "";
}
Text orText(Text text, Text fallback) { return text ? text : fallback; }

TextStyle type(int size, bool bold = false, Align align = Align::Left) {
    TextStyle style;
    style.size = size;
    style.lineHeight = size + 6;
    style.bold = bold;
    style.align = align;
    style.ellipsize = true;
    return style;
}
void label(Canvas &c, Box b, Text str, Align align = Align::Left) {
    auto style = type(16, true, align);
    style.ink = 4;
    c.text(b, str, style);
}
void value(Canvas &c, Box b, Text str, int size = 23, bool tabular = false,
           Align align = Align::Left) {
    auto style = type(size, false, align);
    style.tabular = tabular;
    c.text(b, str, style);
}
void rule(Canvas &c, Box b) { c.fill({b.x, b.y, b.w, 1}, 7); }
void vertical(Canvas &c, int x, int y, int h) { c.fill({x, y, 1, h}, 9); }
void row(Canvas &c, int i, Text labelText, Text reading, int offset = 0) {
    const int y = Top + (i - offset) * Row;
    rule(c, span(0, 8, y, 1));
    label(c, span(0, 3, y + 13, 28), labelText);
    value(c, span(3, 5, y + 9, 34), reading, 22, true, Align::Right);
}
void action(Canvas &c, Box b, Text str) {
    c.border(b, 5);
    c.text({b.x + 4, b.y + 15, b.w - 8, 32}, str, type(22, false, Align::Center));
}
constexpr int FocusActionsY = 402;
constexpr Box FocusPrimary = span(0, 2, FocusActionsY, 58);
constexpr Box FocusSecondary = span(2, 2, FocusActionsY, 58);
constexpr Box FocusPresets[] = {
    span(0, 1, 317, 58), span(1, 1, 317, 58), span(2, 1, 317, 58), span(3, 1, 317, 58)
};

Focus::Command primary(const Focus::View &view) {
    using Focus::Command;
    switch (view.mode) {
    case Focus::Mode::Ready: return Command::Start;
    case Focus::Mode::Running: return Command::Pause;
    case Focus::Mode::Paused: case Focus::Mode::Recovery: return Command::Resume;
    case Focus::Mode::Done: return Command::Confirm;
    }
    return Command::None;
}

const char *focusLabel(Focus::Command command) {
    using Focus::Command;
    switch (command) {
    case Command::Start: return u8"开始";
    case Command::Pause: return u8"暂停";
    case Command::Resume: return u8"继续";
    case Command::Confirm: return u8"确认";
    case Command::End: return u8"提前结束";
    case Command::Skip: return u8"跳过休息";
    default: return "";
    }
}

Focus::Command secondary(const Focus::View &view) {
    using Focus::Command;
    if (view.mode == Focus::Mode::Done)
        return Command::None;
    if (view.phase != Focus::Phase::Work)
        return Command::Skip;
    return view.mode != Focus::Mode::Ready ? Command::End : Command::None;
}

void focusPage(Canvas &c, const Focus::View &view) {
    constexpr const char *phases[] = {u8"专注", u8"短休", u8"长休"};
    constexpr const char *modes[] = {u8"待开始", u8"进行中", u8"已暂停", u8"等待确认", u8"计时中断"};
    rule(c, span(0, 8, Top + 27, 1));
    vertical(c, span(5, 1, 0, 0).x - 8, 175, 276);
    label(c, span(0, 4, 178, 28), phases[unsigned(view.phase)]);
    char text[32];
    std::snprintf(text, sizeof text, u8"%02u 分钟", view.minutes);
    value(c, span(0, 5, 210, 65), text, 48, true);
    label(c, span(0, 5, 279, 30), modes[unsigned(view.mode)]);
    if (view.phase == Focus::Phase::Work && view.mode == Focus::Mode::Ready) {
        const unsigned minutes[] = {25, 45, 60, 90};
        for (unsigned i = 0; i < 4; ++i) {
            std::snprintf(text, sizeof text, "%u", minutes[i]);
            if (view.preset == minutes[i]) {
                const Box box = FocusPresets[i];
                c.fill(box, 0);
                auto style = type(22, true, Align::Center);
                style.ink = 15;
                c.text({box.x, box.y + 15, box.w, 32}, text, style);
            } else {
                action(c, FocusPresets[i], text);
            }
        }
    } else if (view.mode == Focus::Mode::Recovery) {
        value(c, span(0, 5, 321, 32), u8"时间无法确认，可继续或结束", 22);
    }
    label(c, span(5, 3, 184, 28), u8"今日累计专注");
    std::snprintf(text, sizeof text, u8"%u 分钟", view.todayMinutes);
    value(c, span(5, 3, 221, 44), view.dated ? text : "—", 34, true);
    label(c, span(5, 3, 286, 28), u8"今日完成轮数");
    std::snprintf(text, sizeof text, u8"%u 轮", view.rounds);
    value(c, span(5, 3, 321, 45), view.dated ? text : "—", 34, true);
    if (view.storageError)
        label(c, span(5, 3, 387, 26), u8"无法保存专注状态");
    if (!view.dated)
        label(c, span(5, 3, 423, 26), u8"时钟不可用");
    action(c, FocusPrimary, focusLabel(primary(view)));
    if (secondary(view) != Focus::Command::None)
        action(c, FocusSecondary, focusLabel(secondary(view)));
}
void artPanel(Canvas &c, Box b, const ImageView *asset) {
    if (!asset || asset->width <= 0 || asset->height <= 0) {
        label(c, b, u8"暂无立绘");
        return;
    }
    int w = b.w, h = w * asset->height / asset->width;
    if (h > b.h) {
        h = b.h;
        w = h * asset->width / asset->height;
    }
    c.image({b.x + (b.w - w) / 2, b.y + (b.h - h) / 2, w, h}, *asset,
             {0, 0, asset->width, asset->height});
}
void metric(Canvas &c, Box b, const char *name, int64_t count) {
    char text[22] = "—";
    if (count >= 0) {
        if (count < 1000000)
            std::snprintf(text, sizeof text, "%lld", (long long)count);
        else if (count < 1000000000)
            std::snprintf(text, sizeof text, "%.1fM", double(count) / 1000000);
        else
            std::snprintf(text, sizeof text, "%.1fB", double(count) / 1000000000);
    }
    label(c, b, name);
    Box reading{b.x, b.y + 23, b.w, 27};
    // A lossless compact unit is preferred for small counts, then adjust the
    // reading size locally to keep both the number and its unit visible.
    auto compact = type(22);
    compact.tabular = true;
    while (compact.size > 15 && c.measure(text, compact) > reading.w)
        --compact.size;
    c.text(reading, text, compact);
}
void percentage(Canvas &c, Box b, double remaining, int preferredSize) {
    char reading[12] = "—";
    if (remaining >= 0 && remaining <= 100)
        std::snprintf(reading, sizeof reading, "%.1f%%", remaining);
    auto style = type(preferredSize);
    style.tabular = true;
    while (style.size > 28 && c.measure(reading, style) > b.w)
        --style.size;
    c.text(b, reading, style);
}
void chart(Canvas &c, Box b, const Usage &usage) {
    label(c, b, u8"每日用量 / 7 日");
    int64_t peak = -1;
    for (const auto &entry : usage.daily)
        peak = std::max(peak, entry.tokens);
    if (peak < 0) {
        value(c, {b.x, b.y + 28, b.w, 23}, u8"暂无用量记录", 17);
        return;
    }
    const int baseline = b.y + b.h - 20, pitch = b.w / 7;
    rule(c, {b.x, baseline, b.w, 1});
    for (int i = 0; i < 7; ++i) {
        const auto &entry = usage.daily[i];
        const int x = b.x + i * pitch;
        const int h = entry.tokens > 0
            ? std::max(1, int(double(entry.tokens) / double(peak) * (b.h - 44))) : 0;
        if (h > 0) {
            c.fill({x + 12, baseline - h, 12, h}, i == 6 ? 0 : 6);
            if (i == 6)
                c.border({x + 10, baseline - h - 2, 16, h + 4}, 1);
        }
        Text date = entry.date && std::strlen(entry.date) == 10 ? Text(entry.date + 8, 2) : Text();
        value(c, {x, baseline + 3, pitch, 17}, entry.tokens < 0 ? Text("—") : date,
              13, true, Align::Center);
    }
}
void resetPanel(Canvas &c, Box b, const ResetReading &reset) {
    rule(c, b);
    const int split = 145;
    label(c, {b.x, b.y + 7, split, 23}, "NEXT RESET");
    label(c, {b.x + split, b.y + 7, b.w - split, 23}, "RESETS IN");
    char local[12] = "--:--", remaining[32] = "--";
    if (reset.localMinute >= 0) {
        std::snprintf(local, sizeof local, "%02d:%02d", reset.localMinute / 60, reset.localMinute % 60);
        if (reset.remainingMinutes == 0)
            std::snprintf(remaining, sizeof remaining, "RESET DUE");
        else
            std::snprintf(remaining, sizeof remaining, "%02lldH %02lldM",
                          (long long)(reset.remainingMinutes / 60), (long long)(reset.remainingMinutes % 60));
    }
    value(c, {b.x, b.y + 29, split, 35}, local, 26, true);
    value(c, {b.x + split, b.y + 29, b.w - split, 35}, remaining, 24, true);
    const char *status = reset.localMinute < 0 ? "UNAVAILABLE" : reset.cached ? "UTC+8 / CACHED" : "UTC+8";
    value(c, {b.x, b.y + 64, split, 22}, status, 14);
    if (reset.remainingMinutes == 0)
        value(c, {b.x + split, b.y + 64, b.w - split, 22}, "WAITING FOR SYNC", 14);
}
void overview(Canvas &c, const ProductData &d) {
    const auto &u = d.usage;
    label(c, span(0, 2, Top, 24), u8"5 小时额度剩余");
    percentage(c, span(0, 2, Top + 22, 77), u.fiveHour, 72);
    rule(c, span(0, 2, Top + 102, 1));
    label(c, span(0, 2, Top + 117, 24), u8"每周额度剩余");
    percentage(c, span(0, 2, Top + 140, 50), u.weekly, 37);
    if (u.weekly >= 0 && u.weekly <= 100) {
        Box bar = span(0, 2, Top + 190, 8);
        c.border(bar, 6);
        c.fill({bar.x + 2, bar.y + 2, int((bar.w - 4) * u.weekly / 100), 4}, 2);
    }
    label(c, span(0, 2, Top + 205, 23), d.quotaQuality ? d.quotaQuality : "no_data");
    if (d.quotaStamp)
        value(c, span(0, 2, Top + 226, 22), d.quotaStamp, 13, true);
    vertical(c, span(2, 1, 0, 0).x - 8, Top, 237);
    label(c, span(2, 3, Top, 24), u8"CODEX 用量 / TOKEN");
    metric(c, span(2, 1, Top + 27, 48), u8"昨日", u.yesterday);
    const bool local = u.today < 0 && d.localTodayTokens >= 0;
    metric(c, span(3, 2, Top + 27, 48), local ? u8"今日 · 本机 / UTC" : u8"今日",
           local ? d.localTodayTokens : u.today);
    rule(c, span(2, 3, Top + 83, 1));
    metric(c, span(2, 1, Top + 91, 48), u8"近 7 日", u.sevenDays);
    metric(c, span(3, 2, Top + 91, 48), u8"累计用量", u.lifetime);
    rule(c, span(2, 3, Top + 146, 1));
    chart(c, span(2, 3, Top + 153, 82), u);
    vertical(c, span(5, 1, 0, 0).x - 8, Top, Body.h);
    constexpr int resetHeight = 88;
    artPanel(c, span(5, 3, Top, Body.h - resetHeight - Gap), d.art ? d.art->portrait : nullptr);
    resetPanel(c, span(5, 3, Bottom - resetHeight, resetHeight), d.nextReset);
    rule(c, span(0, 5, Top + 247, 1));
    label(c, span(0, 2, Top + 255, 22), u8"最新 Codex 消息");
    value(c, span(0, 5, Top + 279, 30),
          d.messageCount ? d.messages[0].summary : Text(u8"暂无消息"), 21);
    rule(c, span(0, 5, Top + 316, 1));
    label(c, span(0, 1, Top + 325, 22), u8"正在播放");
    value(c, span(1, 4, Top + 322, 28), orText(d.music.title, u8"暂无音乐来源"), 21);
}
constexpr Box DetailBody = span(0, 8, Top + 108, Bottom - Top - 108);
TextStyle detailStyle() {
    auto style = type(23);
    style.lineHeight = 30;
    style.wrap = true;
    style.ellipsize = false;
    return style;
}
void eventTime(Canvas &c, Box b, Text stamp) {
    char raw[30]{}, time[16];
    if (stamp.size < sizeof raw)
        std::memcpy(raw, stamp.data, stamp.size);
    Sync::beijingTime(raw, time);
    value(c, b, time, 16, true);
}
void feed(Canvas &c, const Navigation &n, const ProductData &d) {
    if (d.messages && n.detail >= 0 && n.detail < d.messageCount) {
        const auto &m = d.messages[n.detail];
        label(c, span(0, 2, Top + 2, 25), m.status);
        eventTime(c, span(2, 2, Top + 1, 27), m.occurredAt);
        action(c, back, u8"返回列表");
        value(c, span(0, 6, Top + 35, 44), m.task, 27);
        rule(c, span(0, 8, Top + 91, 1));
        c.text(DetailBody, orText(m.detail, m.summary), detailStyle(), n.scroll);
        return;
    }
    label(c, span(0, 2, Top, 24), u8"当前任务");
    value(c, span(0, 8, Top + 24, 40), orText(d.currentTask, u8"暂无任务"), 27);
    if (!d.messages || !d.messageCount) {
        rule(c, span(0, 8, ListY, 1));
        value(c, span(0, 8, ListY + 30, 45), u8"暂无 Codex 消息", 30);
        value(c, span(0, 8, ListY + 80, 33), u8"连接电脑后显示消息、进度及错误摘要", 20);
        return;
    }
    for (int i = 0; i < VisibleMessages && i + n.scroll < d.messageCount; ++i) {
        const auto &m = d.messages[i + n.scroll];
        const int y = ListY + i * ListRow;
        rule(c, span(0, 8, y, 1));
        eventTime(c, span(0, 2, y + 8, 24), m.occurredAt);
        label(c, span(0, 2, y + 34, 23), m.status);
        c.text(span(2, 6, y + 4, 31), m.task, type(23, true));
        value(c, span(2, 6, y + 35, 25), m.summary, 18);
    }
}
void music(Canvas &c, const Music &m) {
    const int x = Margin, y = Top + 12, side = 270, mid = side / 2;
    c.border({x, y, side, side}, 5);
    c.line(x, y + mid, x + side - 1, y + mid, 9);
    c.line(x + mid, y, x + mid, y + side - 1, 9);
    // Reference record motif, rasterized using a short polygon per circle.
    for (int radius : {88, 20, 4}) {
        const int dx[] = {100, 92, 71, 38, 0, -38, -71, -92, -100, -92, -71, -38, 0, 38, 71, 92};
        for (int i = 0; i < 16; ++i) {
            int a = (i + 1) % 16;
            c.line(x + mid + dx[i] * radius / 100, y + mid + dx[(i + 12) % 16] * radius / 100,
                   x + mid + dx[a] * radius / 100, y + mid + dx[(a + 12) % 16] * radius / 100, 3);
        }
    }
    label(c, span(3, 5, Top, 25), u8"当前曲目");
    auto titleStyle = type(32, true);
    titleStyle.wrap = true;
    c.text(span(3, 5, Top + 32, 80), orText(m.title, u8"暂无音乐来源"), titleStyle);
    auto artistStyle = type(22);
    artistStyle.wrap = true;
    c.text(span(3, 5, Top + 120, 56), orText(m.artist, u8"暂无歌手信息"), artistStyle);
    rule(c, span(3, 5, Top + 200, 1));
    label(c, span(3, 2, Top + 220, 22), u8"播放状态");
    value(c, span(5, 3, Top + 214, 33), orText(m.playback, u8"未知"), 22, false, Align::Right);
    label(c, span(3, 2, Top + 273, 22), u8"来源");
    value(c, span(5, 3, Top + 267, 33), orText(m.source, u8"未连接"), 22, false, Align::Right);
}
void clockText(const RtcReading &r, char *out, size_t n) {
    if (r.valid)
        std::snprintf(out, n, "%02u:%02u", r.hour, r.minute);
    else
        std::snprintf(out, n, "--:--");
}
const char *weatherCondition(const char *code) {
    if (!code)
        return u8"天气状况未知";
    const char *codes[] = {"clear", "partly_cloudy", "cloudy", "rain", "showers",
                           "snow", "fog", "thunderstorm"};
    const char *names[] = {u8"晴", u8"局部多云", u8"阴", u8"雨", u8"阵雨",
                           u8"雪", u8"雾", u8"雷雨"};
    for (unsigned i = 0; i < sizeof codes / sizeof *codes; ++i)
        if (std::strcmp(code, codes[i]) == 0)
            return names[i];
    return u8"天气状况未知";
}
void weatherIcon(Canvas &c, int x, int y, const char *code) {
    const bool clear = code && std::strcmp(code, "clear") == 0;
    const bool partly = code && std::strcmp(code, "partly_cloudy") == 0;
    if (!code || std::strcmp(code, "unknown") == 0) {
        c.line(x+6, y+12, x+21, y+12);
        return;
    }
    if (clear || partly) {
        const int cx = x + 11, cy = y + 9;
        c.border({cx-4, cy-4, 9, 9}, 0);
        c.line(cx-9, cy, cx-6, cy); c.line(cx+6, cy, cx+9, cy);
        c.line(cx, cy-8, cx, cy-6); c.line(cx, cy+6, cx, cy+8);
        if (clear) return;
    }
    c.line(x+1,y+17,x+5,y+12); c.line(x+5,y+12,x+10,y+12);
    c.line(x+10,y+12,x+14,y+7); c.line(x+14,y+7,x+20,y+7);
    c.line(x+20,y+7,x+24,y+12); c.line(x+24,y+12,x+27,y+12);
    c.line(x+27,y+12,x+29,y+16); c.line(x+29,y+16,x+26,y+19);
    c.line(x+26,y+19,x+3,y+19); c.line(x+3,y+19,x+1,y+17);
    if (!std::strcmp(code, "fog")) {
        c.line(x+5,y+23,x+26,y+23); c.line(x+8,y+26,x+23,y+26);
    } else if (!std::strcmp(code, "thunderstorm")) {
        c.line(x+17,y+20,x+12,y+23); c.line(x+12,y+23,x+17,y+23);
        c.line(x+17,y+23,x+13,y+28);
    } else if (!std::strcmp(code, "snow")) {
        for (int k = 8; k <= 24; k += 8) {
            c.line(x+k-2,y+24,x+k+2,y+24); c.line(x+k,y+22,x+k,y+26);
        }
    } else if (!std::strcmp(code, "rain") || !std::strcmp(code, "showers")) {
        for (int k = 8; k <= 24; k += 8)
            c.line(x+k,y+22,x+k-2,y+27);
    }
}
void today(Canvas &c, const Navigation &n, const ProductData &d) {
    const auto localDate = Services::localDate(d.rtc);
    label(c, span(0, 3, Top, 24), u8"本地时间");
    if (localDate.year) {
        constexpr const char *weekdays[] = {u8"星期一", u8"星期二", u8"星期三", u8"星期四",
                                            u8"星期五", u8"星期六", u8"星期日"};
        char time[16], date[40];
        clockText(d.rtc, time, sizeof time);
        std::snprintf(date, sizeof date, "%04d-%02d-%02d  %s", localDate.year, localDate.month,
                      localDate.day, weekdays[int(Gregorian::weekday(localDate))]);
        value(c, span(0, 3, Top + 24, 28), date, 20, true);
        value(c, span(0, 3, Top + 47, 64), time, 52, true);
    } else {
        value(c, span(0, 3, Top + 30, 33), u8"时钟不可用", 23);
    }
    vertical(c, span(3, 1, 0, 0).x - 9, Top, 126);
    label(c, span(3, 5, Top, 24), u8"室外天气");
    if (d.weatherPlace) {
        value(c, span(3, 3, Top + 25, 28), d.weatherPlace, 21);
        value(c, span(3, 2, Top + 54, 39), d.weather, 30, true);
        const int x = span(3, 1, 0, 0).x;
        weatherIcon(c, x + 132, Top + 58, d.weatherCondition);
        label(c, {x + 168, Top + 58, 146, 30}, weatherCondition(d.weatherCondition));
        label(c, span(3, 5, Top + 104, 23), d.weatherStamp);
        value(c, span(6, 2, Top + 27, 22), d.weatherMetrics[0], 12);
        value(c, span(6, 2, Top + 53, 22), d.weatherMetrics[1], 12);
    } else {
        value(c, span(3, 5, Top + 40, 34), orText(d.weather, u8"天气来源未接入"), 22);
    }
    rule(c, span(0, 8, 262, 1));
    label(c, span(0, 8, 268, 24), u8"未来五日");
    if (!d.forecastCount)
        value(c, span(0, 8, 301, 26), u8"暂无预报", 18);
    for (int i = 0; i < d.forecastCount; ++i) {
        const auto &day = d.forecast[i];
        const int x = Margin + 181 * i;
        if (i) vertical(c, x - 9, 294, 64);
        value(c, {x, 293, 81, 23}, day.date, 17, true);
        weatherIcon(c, x + 96, 292, day.code);
        label(c, {x, 317, 163, 22}, day.description);
        value(c, {x, 340, 95, 21}, day.range, 15, true);
        value(c, {x + 98, 340, 65, 21}, day.rain, 14, true);
    }
    rule(c, span(0, 8, 366, 1));
    label(c, span(0, 1, 369, 24), u8"今日日程");
    if (d.agendaNotice && d.eventCount)
        label(c, span(2, 1, 369, 24), d.agendaNotice);
    if (localDate.year && d.nextAgenda) {
        label(c, span(3, 1, 369, 24), u8"下一项");
        value(c, span(4, 1, 369, 24), d.nextAgendaTime, 16, true);
        value(c, span(5, 3, 369, 24), d.nextAgenda, 17);
    }
    if (!d.eventCount) {
        value(c, span(0, 8, AgendaY + 14, 32), orText(d.agenda, u8"日历来源未接入"), 22);
        return;
    }
    char count[40];
    std::snprintf(count, sizeof count, "%02d–%02d / %02d", n.scroll + 1,
                  std::min(n.scroll + VisibleAgenda, d.eventCount), d.eventCount);
    value(c, span(1, 1, 369, 24), count, 16, true);
    for (int i = 0; i < VisibleAgenda && i + n.scroll < d.eventCount; ++i) {
        const auto &item = d.events[i + n.scroll];
        const int y = AgendaY + i * AgendaRow;
        rule(c, span(0, 8, y, 1));
        char start[16];
        Text when(item.minute == -1 ? u8"全天" : u8"跨日");
        if (item.minute >= 0) {
            std::snprintf(start, sizeof start, "%02d:%02d", item.minute / 60, item.minute % 60);
            when = start;
        }
        value(c, span(0, 1, y + 7, 28), when, 18, true);
        auto eventStyle = type(17);
        eventStyle.lineHeight = 19;
        eventStyle.wrap = true;
        c.text(span(1, 7, y + 1, 42), item.title, eventStyle);
    }
}
void life(Canvas &c, const Navigation &n, const ProductData &d) {
    if (n.page == Page::Today) {
        today(c, n, d);
    } else if (n.page == Page::Nivea) {
        const auto *art = d.art;
        const bool frame = art && art->frames && d.frameIndex < art->frameCount;
        rule(c, span(0, 8, Top + 27, 1));
        artPanel(c, span(0, 5, Top + 39, Body.h - 46),
                 frame ? &art->frames[d.frameIndex] : art ? art->portrait : nullptr);
        vertical(c, span(5, 1, 0, 0).x - 8, Top + 39, Body.h - 48);
        label(c, span(5, 3, Top + 62, 26), u8"动作");
        value(c, span(5, 3, Top + 98, 49), frame ? u8"当前帧" : u8"静态立绘", 33);
        if (!frame)
            value(c, span(5, 3, Top + 160, 32), u8"尚无动作序列", 20);
    } else {
        focusPage(c, d.focus);
    }
}
void systemPage(Canvas &c, const Navigation &n, const ProductData &d) {
    char buffer[64];
    switch (n.page) {
    case Page::Device:
        row(c, 0, u8"设备型号", "LILYGO T5-4.7-S3 / H716");
        row(c, 1, u8"固件版本", "Nivea Ink V0.1 / M7 W2/W3");
        clockText(d.rtc, buffer, sizeof buffer);
        row(c, 2, u8"实时时钟", buffer);
        std::snprintf(buffer, sizeof buffer, "%u / %u / %u B", d.internalFree, d.internalMin, d.internalBlock);
        row(c, 3, "Heap / free · min · block", d.memorySampled ? buffer : "--");
        std::snprintf(buffer, sizeof buffer, "%u / %u / %u B", d.spiramFree, d.spiramMin, d.spiramBlock);
        row(c, 4, "PSRAM / free · min · block", d.memorySampled ? buffer : "--");
        std::snprintf(buffer, sizeof buffer, "SPIFFS %u B free", d.fsFree);
        if (d.nvsCache)
            std::snprintf(buffer, sizeof buffer, "NVS fallback / %u free entries", d.nvsFreeEntries);
        row(c, 5, "Cache storage", d.fsMounted || d.nvsCache ? buffer : "Not mounted");
        row(c, 6, "Cache mount", d.cacheMount);
        break;
    case Page::Connections:
        row(c, 0, "WI-FI", d.wifi);
        row(c, 1, u8"蓝牙 BLE", u8"未配置");
        row(c, 2, u8"电脑 / Bridge", d.bridge);
        row(c, 3, u8"手机直连", u8"未配置");
        row(c, 4, u8"手机数据来源", d.phoneData ? u8"已有桥接快照" : u8"暂无数据");
        break;
    case Page::Hardware: {
        const char *fields[] = {u8"画面面板", u8"电容触控", u8"实时时钟", u8"用户按键",
            u8"I²C 总线", u8"外接传感器", u8"TF 存储", u8"电量监测"};
        const char *values[] = {"ED047TC1 / 4.7 in", d.touchReady ? "GT911 ready" : u8"不可用",
            d.rtc.valid ? "PCF8563 / valid" : u8"时钟不可用", "IO21 / WORK · LIFE · SYSTEM",
            d.busReady ? u8"已初始化" : u8"不可用", u8"未接入", u8"未接入", u8"未接入"};
        for (int i = n.scroll; i < std::min(8, n.scroll + HardwareRows); ++i)
            row(c, i, fields[i], values[i], n.scroll);
        break;
    }
    case Page::Display:
        row(c, 0, u8"画布", u8"960 × 540 / 横屏");
        row(c, 1, u8"灰阶格式", u8"4-bit / 16 级灰阶");
        row(c, 2, u8"帧缓冲", "259,200 B / PSRAM");
        row(c, 4, "Font atlas", "Flash mapped / 0 B heap");
        row(c, 3, u8"刷新方式", u8"事件驱动 / 全屏清除");
        label(c, span(0, 8, Top + 250, 22), u8"灰阶校验");
        for (int i = 0; i < 16; ++i)
            c.fill({Margin + i * 56, Top + 276, 56, 35}, i);
        c.border({Margin, Top + 276, 896, 35}, 7);
        break;
    case Page::Maintenance:
        if (n.detail == 0) {
            label(c, span(0, 5, Top + 12, 30), u8"设备事件日志");
            action(c, back, u8"返回");
            for (unsigned i = 0; i < d.logCount; ++i) {
                const int y = Top + 63 + int(i) * 45;
                rule(c, span(0, 8, y, 1));
                value(c, span(0, 8, y + 7, 32), d.log[d.logCount - i - 1], 20);
            }
        } else {
            row(c, 0, u8"固件版本", "V0.1 / M7 W2/W3");
            std::snprintf(buffer, sizeof buffer, u8"%u 次刷新 / %u 条日志", d.refreshes, d.logCount);
            row(c, 1, u8"维护记录", buffer);
            row(c, 2, "OTA", u8"未接入");
            label(c, span(0, 8, Top + 151, 25), u8"最新设备事件");
            value(c, span(0, 8, Top + 175, 34),
                  d.logCount ? d.log[d.logCount - 1] : u8"暂无事件");
            std::snprintf(buffer, sizeof buffer, "Q %u/3 peak %u  ·  saved modules restored %u  ·  display faults %u",
                          d.queued, d.queuePeak, d.restored, d.displayFaults);
            value(c, span(0, 8, Top + 285, 30), buffer, 18);
            if (d.logCount)
                action(c, logButton, u8"查看事件日志");
        }
        break;
    default:
        break;
    }
}
void githubPage(Canvas &c, const Navigation &n, const ProductData &d) {
    const auto &gh = d.github;
    label(c, span(0, 3, Top, 23), orText(gh.account, "GITHUB REST"));
    if (n.detail < 0)
        label(c, span(5, 3, Top, 23), d.githubCache, Align::Right);
    if (strcmp(gh.state, "ready")) {
        const char *state = !strcmp(gh.state, "unconfigured") ? "GitHub is not configured" :
            !strcmp(gh.state, "auth_failed") ? "GitHub authorization failed" :
            !strcmp(gh.state, "rate_limited") ? "GitHub rate limit reached" : "GitHub unavailable";
        value(c, span(0, 5, Top + 26, 28), state, 21);
    }
    if (n.detail >= 0 && n.detail < gh.count) {
        const auto &repo = gh.rows[n.detail];
        action(c, back, u8"返回");
        value(c, span(0, 6, Top + 55, 37), repo.id, 26);
        label(c, span(0, 2, Top + 98, 23), orText(repo.language, "--"));
        eventTime(c, span(2, 2, Top + 98, 23), repo.activityAt);
        metric(c, span(4, 1, Top + 98, 24), "STARS", repo.stars);
        metric(c, span(5, 1, Top + 98, 24), "FORKS", repo.forks);
        auto style = detailStyle();
        style.ellipsize = true;
        c.text(span(0, 8, Top + 154, 82), orText(repo.description, "No description"), style);
        label(c, span(0, 2, Top + 246, 24), "LATEST COMMIT");
        value(c, span(2, 6, Top + 245, 26), orText(repo.commit, "--"), 20);
        label(c, span(0, 2, Top + 281, 24), "LATEST RELEASE");
        value(c, span(2, 6, Top + 280, 26), orText(repo.release, "--"), 20);
        return;
    }
    if (gh.account && (gh.count || !strcmp(gh.state, "ready"))) {
        const int top = Top + 21;
        if (!strcmp(gh.state, "ready")) {
            metric(c, span(0, 2, top, 24), "OWNED PUBLIC", gh.owned);
            metric(c, span(2, 2, top, 24), "STARS", gh.stars);
            metric(c, span(4, 2, top, 24), "FORKS", gh.forks);
        }
        if (gh.partial)
            label(c, span(6, 2, top + 23, 23), "Partial inventory", Align::Right);
        if (!gh.count)
            value(c, span(0, 8, ListY + 16, 33), gh.owned == 0 ? "No public repositories" : "No selected repositories", 23);
    }
    for (int i = 0; i < VisibleMessages && n.scroll + i < gh.count; ++i) {
        const auto &repo = gh.rows[n.scroll + i];
        const int y = ListY + i * ListRow;
        rule(c, span(0, 8, y, 1));
        value(c, span(0, 6, y + 4, 30), repo.id, 23);
        label(c, span(0, 1, y + 35, 23), orText(repo.language, "--"));
        value(c, span(1, 5, y + 33, 25), orText(repo.description, "No description"), 18);
        eventTime(c, span(6, 2, y + 7, 24), repo.activityAt);
        char counts[64], stars[22] = "--", forks[22] = "--";
        if (repo.stars >= 0)
            std::snprintf(stars, sizeof stars, "%lld", (long long)repo.stars);
        if (repo.forks >= 0)
            std::snprintf(forks, sizeof forks, "%lld", (long long)repo.forks);
        std::snprintf(counts, sizeof counts, "%s stars / %s forks", stars, forks);
        label(c, span(6, 2, y + 35, 23), counts);
    }
}
constexpr int NewsRows = 4;
constexpr int NewsRowHeight = 75;
constexpr int NewsListY = Top + 43;
void newsPage(Canvas &c, const Navigation &n, const NewsData &news) {
    const auto *status = news.status ? news.status : u8"尚未获取新闻";
    if (!news.count)
        value(c, span(0, 5, Top, 35), status, 24);
    else
        label(c, span(0, 3, Top + 3, 28), status);
    if (news.cached)
        label(c, span(3, 1, Top + 3, 28), u8"缓存");
    if (news.updatedAt) {
        char observed[48];
        std::snprintf(observed, sizeof observed, u8"更新 %s UTC+8", news.updatedAt);
        label(c, span(4, 3, Top + 3, 28), observed);
    }
    if (!news.count)
        return;
    char folio[16];
    std::snprintf(folio, sizeof folio, "%02d / %02d",
                  n.scroll / NewsRows + 1, (news.count + NewsRows - 1) / NewsRows);
    value(c, span(7, 1, Top + 3, 28), folio, 17, true, Align::Right);
    for (int i = 0; i < NewsRows && i + n.scroll < news.count; ++i) {
        const auto &item = news.rows[i + n.scroll];
        const int y = NewsListY + i * NewsRowHeight;
        rule(c, span(0, 8, y, 1));
        value(c, span(0, 6, y + 6, 32), item.title, 23);
        if (item.publishedAt)
            eventTime(c, span(6, 2, y + 8, 22), item.publishedAt);
        label(c, span(0, 1, y + 43, 24), item.source);
        label(c, span(1, 1, y + 43, 24), item.category);
        value(c, span(2, 6, y + 40, 27), item.summary, 18);
    }
}
int scrollLimit(const Navigation &n, const ProductData &d) {
    if (n.page == Page::Hardware)
        return 8 - HardwareRows;
    if (n.page == Page::News)
        return d.news.count ? (d.news.count - 1) / NewsRows * NewsRows : 0;
    if (n.page == Page::Today)
        return std::max(0, d.eventCount - VisibleAgenda);
    if (n.page == Page::GitHub)
        return n.detail < 0 ? std::max(0, d.github.count - VisibleMessages) : 0;
    if (n.page != Page::Feed || !d.messages)
        return 0;
    if (n.detail < 0)
        return std::max(0, d.messageCount - VisibleMessages);
    if (n.detail >= d.messageCount)
        return 0;
    const auto &m = d.messages[n.detail];
    const auto style = detailStyle();
    const int lines = Canvas::lineCount(orText(m.detail, m.summary), DetailBody.w, style);
    return std::max(0, lines - DetailBody.h / style.lineHeight);
}
int listCount(Page page, const ProductData &d) {
    return page == Page::GitHub ? d.github.count : d.messageCount;
}
Text listId(Page page, const ProductData &d, int index) {
    return page == Page::GitHub ? d.github.rows[index].id : d.messages[index].id;
}
bool sameText(Text left, Text right) {
    return left.size == right.size && std::memcmp(left.data, right.data, left.size) == 0;
}
} // namespace

void ProductData::record(const char *message) {
    if (logCount == 6) {
        for (unsigned i = 1; i < 6; ++i)
            log[i - 1] = log[i];
        --logCount;
    }
    log[logCount++] = message;
    changed(Page::Maintenance);
}
void drawPage(Canvas &c, const Navigation &n, const ProductData &d) {
    const auto &route = Routes[int(n.page)];
    c.text(span(0, 3, 17, 30), "NIVEA INK", type(21, true));
    label(c, span(4, 4, 20, 26), sectionName(route.section), Align::Right);
    rule(c, span(0, 8, 53, 1));
    label(c, span(0, 5, 62, 24), route.name);
    c.text(span(0, 8, 85, 42), titles[int(n.page)], type(34, true));

    const Box saved = c.clip;
    c.clip = intersect(c.clip, Body);
    switch (n.page) {
    case Page::Overview: overview(c, d); break;
    case Page::Feed: feed(c, n, d); break;
    case Page::Music: music(c, d.music); break;
    case Page::GitHub: githubPage(c, n, d); break;
    case Page::Calendar: {
        const auto key = CalendarPage::request(n.calendar, d.rtc);
        const auto view = d.calendarEvents ? d.calendarEvents->view(key, d.calendarNow) :
            CalendarEvents::View{d.calendarEventsConfigured ? CalendarEvents::Status::Error :
                                 CalendarEvents::Status::Unconfigured, nullptr, nullptr};
        CalendarPage::draw(c, n.calendar, d.rtc, view);
        break;
    }
    case Page::News: newsPage(c, n, d.news); break;
    default:
        if (route.section == Section::Life)
            life(c, n, d);
        else
            systemPage(c, n, d);
    }
    c.clip = saved;

    rule(c, span(0, 8, 490, 1));
    value(c, span(0, 6, 502, 29),
          orText(d.footer[int(n.page)], "NIVEA INK / V0.1"), 16);
    if (scrollLimit(n, d) > 0)
        label(c, span(6, 1, 502, 28), u8"上下滑动", Align::Right);
    int first = int(n.page), last = first;
    while (first > 0 && Routes[first - 1].section == route.section)
        --first;
    while (last + 1 < int(Page::Count) && Routes[last + 1].section == route.section)
        ++last;
    char folio[24];
    std::snprintf(folio, sizeof folio, "%02d / %02d", int(n.page) - first + 1, last - first + 1);
    value(c, span(7, 1, 502, 28), folio, 17, true, Align::Right);
}
void reconcileDetails(Navigation &n, const ProductData &d) {
    if (n.page == Page::Calendar)
        CalendarPage::reconcile(n.calendar, d.rtc);
    if ((n.page == Page::Feed || n.page == Page::GitHub) && n.detail >= 0 && n.detailIdSize) {
        int i = 0;
        Text selected(n.detailId, n.detailIdSize);
        while (i < listCount(n.page, d) && !sameText(listId(n.page, d, i), selected))
            ++i;
        if (i == listCount(n.page, d)) {
            n.detail = -1;
            n.detailIdSize = 0;
            n.scroll = 0;
        } else
            n.detail = i;
    }
    n.scroll = std::min(n.scroll, scrollLimit(n, d));
}
void rememberPresentedRows(Navigation &n, const ProductData &d) {
    if (n.page == Page::Calendar)
        CalendarPage::remember(n.calendar, d.rtc);
    n.presentedList = (n.page == Page::Feed || n.page == Page::GitHub) && n.detail < 0;
    if (!n.presentedList)
        return;
    for (int i = 0; i < VisibleMessages; ++i) {
        auto &row = n.presentedRows[i];
        const auto id = i + n.scroll < listCount(n.page, d) ? listId(n.page, d, i + n.scroll) : Text();
        row.size = std::min(id.size, sizeof row.data);
        std::memcpy(row.data, id.data, row.size);
    }
}
Focus::Command focusAction(Gesture g, const Focus::View &view) {
    using Focus::Command;
    if (g.kind != GestureKind::Tap)
        return Command::None;
    if (FocusPrimary.contains(g.x, g.y))
        return primary(view);
    if (FocusSecondary.contains(g.x, g.y))
        return secondary(view);
    if (view.phase == Focus::Phase::Work && view.mode == Focus::Mode::Ready) {
        const Command choices[] = {Command::Set25, Command::Set45, Command::Set60, Command::Set90};
        for (unsigned i = 0; i < 4; ++i)
            if (FocusPresets[i].contains(g.x, g.y))
                return choices[i];
    }
    return Command::None;
}

bool interact(Navigation &n, Gesture g, const ProductData &d) {
    if (g.kind == GestureKind::Left)
        return n.adjacent(1);
    if (g.kind == GestureKind::Right)
        return n.adjacent(-1);
    if (n.page == Page::Calendar) {
        const auto key = CalendarPage::request(n.calendar, d.rtc);
        const auto *list = d.calendarEvents ? d.calendarEvents->view(key, d.calendarNow).list : nullptr;
        if (g.kind == GestureKind::Tap)
            return CalendarPage::tap(n.calendar, g.x, g.y, d.rtc, list);
        if (g.kind == GestureKind::Up || g.kind == GestureKind::Down)
            return CalendarPage::moveEvents(n.calendar, g.kind == GestureKind::Up ? 1 : -1, list);
        return false;
    }
    if (g.kind == GestureKind::Up || g.kind == GestureKind::Down)
        return n.moveScroll((g.kind == GestureKind::Up ? 1 : -1) * (n.page == Page::News ? NewsRows : 1),
                            scrollLimit(n, d));
    if (g.kind != GestureKind::Tap)
        return false;
    if (n.page == Page::Maintenance) {
        if (n.detail == 0 && back.contains(g.x, g.y)) {
            n.detail = -1;
            return true;
        }
        if (n.detail == -1 && d.logCount && logButton.contains(g.x, g.y)) {
            n.detail = 0;
            return true;
        }
        return false;
    }
    if (n.page != Page::Feed && n.page != Page::GitHub)
        return false;
    if (n.detail >= 0) {
        if (!back.contains(g.x, g.y))
            return false;
        n.detail = -1;
        n.detailIdSize = 0;
        n.scroll = 0;
        return true;
    }
    if (!listCount(n.page, d) || !Box{Margin, ListY, Body.w, ListRow * VisibleMessages}.contains(g.x, g.y))
        return false;
    int row = (g.y - ListY) / ListRow;
    int selected = n.scroll + row;
    if (n.presentedList) {
        const auto &shown = n.presentedRows[row];
        Text id(shown.data, shown.size);
        if (!id)
            return false;
        selected = 0;
        while (selected < listCount(n.page, d) && !sameText(listId(n.page, d, selected), id))
            ++selected;
    }
    if (selected >= listCount(n.page, d))
        return false;
    n.detail = selected;
    const auto id = listId(n.page, d, selected);
    n.detailIdSize = std::min(id.size, sizeof n.detailId);
    std::memcpy(n.detailId, id.data, n.detailIdSize);
    n.scroll = 0;
    return true;
}

