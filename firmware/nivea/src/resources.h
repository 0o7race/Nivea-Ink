#pragma once
#include "canvas.h"
struct ArtResources {
    const ImageView *idle;
    const ImageView *alternates;
    size_t alternateCount;
    const ImageView *portraitAt(size_t index) const;
};
const ArtResources &localArt();
extern const Typeface OverviewNumbers29, OverviewNumbers37, OverviewNumbers60, OverviewNumbers70;
extern const Typeface TodayNumbers56, TodayNumbers70;
extern const Typeface CalendarNumbers76, CalendarNumbers91;
extern const Typeface FocusNumbers166;
