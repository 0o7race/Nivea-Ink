#include "receiver.h"
#include "sync_view.h"
#include "http_tests.h"
#include <chrono>
#include <iostream>
#include <sstream>
int main() {
    std::ostringstream raw;
    raw << std::cin.rdbuf();
    HttpTests::Socket socket{raw.str()};
    HttpTests::Reply reply;
    if (HttpTests::read(socket, reply) != 200) return 1;
    const auto now = std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::system_clock::now().time_since_epoch()).count();
    Sync::Receiver receiver;
    receiver.configure("", "", "phone", false);
    auto accept = [&]() { return receiver.accept(reply.body, reply.size, Sync::Calendar,
        Sync::Origin::Bridge, now, reply.online, reply.stale); };
    if (std::strcmp(accept(), "SOURCE")) return 2;
    receiver.configure("", "", "computer", false);
    if (std::strcmp(accept(), "OK")) return 3;
    Sync::Projection projection;
    ProductData ui;
    projection.update(ui, receiver, now);
    return ui.eventCount == 1 && ui.events[0].minute == -1 ? 0 : 4;
}
