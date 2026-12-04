#include "resources.h"
#include <algorithm>

namespace {
const uint8_t alpha[] = {
#include "../assets/roboto-alpha.inc"
};
struct Metric {
    uint16_t offset;
    uint8_t w, h, advance;
    int8_t left, top;
};
const Metric metrics[] = {
#include "../assets/roboto-metrics.inc"
};
const uint8_t cjkAlpha[] = {
#include "../assets/cjk-alpha.inc"
};
struct CjkMetric {
    uint32_t codepoint, offset;
    uint8_t w, h, advance;
    int8_t left, top;
};
static_assert(sizeof(CjkMetric) == 16, "Font report assumes 16-byte metrics");
const CjkMetric cjkMetrics[] = {
#include "../assets/cjk-metrics.inc"
};
bool lookup(uint32_t cp, Glyph &glyph) {
    if (cp >= 32 && cp <= 126) {
        const auto &m = metrics[cp - 32];
        glyph = {alpha + m.offset, m.w, m.h, m.advance, m.left, m.top};
        return true;
    }
    const auto *end = cjkMetrics + sizeof(cjkMetrics) / sizeof(*cjkMetrics);
    const auto *m = std::lower_bound(cjkMetrics, end, cp, [](const CjkMetric &entry, uint32_t codepoint) {
        return entry.codepoint < codepoint;
    });
    if (m == end || m->codepoint != cp)
        return false;
    glyph = {cjkAlpha + m->offset, m->w, m->h, m->advance, m->left, m->top};
    return true;
}
bool japaneseLookup(uint32_t cp, Glyph &glyph) {
    return lookup(cp + 0x110000, glyph) || lookup(cp, glyph);
}
const uint8_t portraitPixels[] = {
#include "../assets/portrait-g4.inc"
};
static_assert(sizeof(portraitPixels) == 288 * 384 / 2, "Invalid portrait size");
const ImageView portrait = {portraitPixels, sizeof(portraitPixels), 288, 384, 144, Format::Gray4};
const ArtResources art = {&portrait, nullptr, 0};
} // namespace
const Typeface ProductFont = {24, 20, lookup};
const ArtResources &localArt() { return art; }

const Typeface JapaneseProductFont = {24, 20, japaneseLookup};
