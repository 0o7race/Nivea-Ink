#pragma once
#include "canvas.h"
namespace Layout {
constexpr int Margin = 32, Gap = 16, Column = 98, Pitch = Column + Gap;
constexpr int Top = 132, Bottom = 482, Row = 48;
constexpr Box Body{Margin, Top, 896, Bottom - Top};
constexpr Box span(int column, int count, int y, int h) {
    return {Margin + column * Pitch, y, count * Pitch - Gap, h};
}
constexpr Box back = span(6, 2, Top, 58);
constexpr Box logButton = span(0, 3, Top + 217, 58);
constexpr int ListY = Top + 72, ListRow = 64, VisibleMessages = 4;
constexpr int AgendaY = 393, AgendaRow = 44, VisibleAgenda = (Bottom - AgendaY) / AgendaRow;
constexpr int HardwareRows = 7;
} // namespace Layout

