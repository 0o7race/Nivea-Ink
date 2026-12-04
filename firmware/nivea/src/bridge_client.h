#pragma once
#include "pages.h"
namespace BridgeClient {
void loadDisplayFaults(ProductData &);
void recordDisplayFault(ProductData &);
void sampleDiagnostics(ProductData &);
void begin(ProductData &);
void poll(ProductData &, uint32_t now);
void pollCalendar(ProductData &, const Navigation &, uint32_t now);
} // namespace BridgeClient
