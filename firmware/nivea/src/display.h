#pragma once

#include "canvas.h"
#include <stddef.h>
#include <stdint.h>

class Display {
public:
    static constexpr int Width = 960;
    static constexpr int Height = 540;
    static constexpr size_t FrameBytes = (Width / 2) * Height;

    bool begin();
    void clearFrame();
    Canvas canvas() { return Canvas(frame_); }
    bool refresh();
    const uint8_t *pixels() const { return frame_; }

private:
    bool firstRefresh_ = true;
    uint8_t *frame_ = nullptr;
};