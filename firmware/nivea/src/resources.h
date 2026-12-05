#pragma once
#include "canvas.h"
struct ArtResources {
    const ImageView *idle;
    const ImageView *alternates;
    size_t alternateCount;
    const ImageView *portraitAt(size_t index) const;
};
const ArtResources &localArt();
