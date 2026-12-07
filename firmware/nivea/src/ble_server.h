#pragma once
#include <cstddef>
namespace BleServer {
using Delivery = bool (*)(const char *, size_t);
void begin(Delivery);
void poll();
bool connected();
void setRequest(int first, int day, int offset);
bool deliver(const char *, size_t);
}
