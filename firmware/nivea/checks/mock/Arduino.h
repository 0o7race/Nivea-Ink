#pragma once
#include <cstdio>
#include <cstdint>
#include <cstring>
struct TestSerial {
    void begin(int){}
    void println(const char *s){std::puts(s);}
    template<class... Args> void printf(const char *fmt,Args... args){std::printf(fmt,args...);}
};
extern TestSerial Serial;
uint32_t millis();
void delay(unsigned);
bool psramFound();
void *ps_malloc(size_t);
