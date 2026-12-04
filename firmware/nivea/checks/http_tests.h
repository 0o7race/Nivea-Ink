#pragma once
#include "bridge_http.h"
#include <string>
#include <cstring>
#include <cassert>
namespace HttpTests {
struct Socket {
    std::string wire;
    size_t pos = 0;
    bool stall = false;
    int available() { return int(std::min<size_t>(11, wire.size() - pos)); }
    bool connected() { return stall || available(); }
    int read() { return (unsigned char)wire[pos++]; }
    int read(uint8_t *out, int n) {
        n = std::min(n, available());
        memcpy(out, wire.data() + pos, n);
        pos += n;
        return n;
    }
};
struct Reply {
    char *body = nullptr;
    int size = 0;
    bool online = false, stale = false;
    ~Reply() { free(body); }
};
inline int read(Socket &socket, Reply &reply, int maxBody = 65536, bool snapshot = false) {
    uint32_t clock = 0;
    return BridgeClient::readResponse(
        socket, reply, [&] { return clock; }, [&](int ms) { clock += ms; },
        [](int n) { return static_cast<char *>(malloc(n + 1)); }, maxBody, snapshot);
}
inline void run() {
    const std::string ok = "HTTP/1.0 200 OK\r\nX-Nivea-Mode: live\r\nX-Nivea-Status: live\r\n";
    auto verify = [&](std::string wire, int expected, bool stall = false) {
        Socket s{wire, 0, stall};
        Reply r;
        assert(read(s, r) == expected);
        if (expected == 200)
            assert(r.size == 2 && r.online && !memcmp(r.body, "{}", 2));
    };
    verify(ok + "Content-Length: 2\r\n\r\n{}", 200);
    verify(ok + "Content-Length: 2\r\n\r\n{", -1);
    verify(ok + "Content-Length: 2\r\n\r\n{", -1, true);
    verify(ok + "Content-Length: 65537\r\n\r\n", -2);
    verify(ok + "Content-Length: 2\r\nContent-Length: 2\r\n\r\n{}", -2);
    verify(ok + "Transfer-Encoding: chunked\r\n\r\n", -2);
    verify("HTTP/1.0 200 OK\r\nX-Nivea-Mode: demo\r\nX-Nivea-Status: live\r\nContent-Length: "
           "2\r\n\r\n{}",
           -2);
    verify("HTTP/1.0 401 Unauthorized\r\n", 401);
    verify("HTTP/1.0 503 Service Unavailable\r\n", 503);
    verify("HTTP/1.0 302 Found\r\n", 302);
    verify(ok + std::string(513, 'a') + "\r\n", -2);
    verify("", -1, true);
    verify(ok + "Content-Length: 2\r\n\r\n{}", 200);
}
} // namespace HttpTests
