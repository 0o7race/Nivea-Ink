#include "receiver.h"
#include "sync_view.h"
#include "http_tests.h"
#include <iostream>
#include <sstream>
#include <chrono>
int main(int argc, char **argv) {
    std::ostringstream raw; raw << std::cin.rdbuf();
    HttpTests::Socket socket{raw.str()}; HttpTests::Reply r;
    if(HttpTests::read(socket,r)!=200) return 2;
    Sync::Receiver rx; rx.configure("Open-Meteo","","",true);
    auto ms=std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::system_clock::now().time_since_epoch()).count();
    auto result=rx.accept(r.body,r.size,Sync::Weather,Sync::Origin::Bridge,ms,r.online,r.stale);
    if(strcmp(result,"OK")) { std::cout<<result; return 1; }
    Sync::Projection view; ProductData data; view.update(data,rx,ms);
    if (argc == 2 && data.forecastCount != std::atoi(argv[1])) return 4;
    return data.weatherPlace.size && data.weather && rx.quality(Sync::Weather,ms)==Sync::Quality::Live ? 0 : 3;
}
