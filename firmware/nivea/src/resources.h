#pragma once
#include "canvas.h"
struct ArtResources {
    const ImageView *portrait;
    const ImageView *frames;
    size_t frameCount;
};
const ArtResources &localArt();
