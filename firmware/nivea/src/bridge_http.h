#pragma once
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>

namespace BridgeClient {
inline int comparePrefix(const char *a, const char *b, size_t max) {
    for (size_t i = 0; i < max; ++i) {
        int left = a[i], right = b[i];
        if (left >= 'A' && left <= 'Z')
            left += 32;
        if (right >= 'A' && right <= 'Z')
            right += 32;
        if (left != right || !left)
            return left - right;
    }
    return 0;
}
inline int compareLine(const char *a, const char *b) { return comparePrefix(a, b, SIZE_MAX); }
// The caller owns any allocated reply buffer, including after a short read.
template <class Socket, class Reply, class Clock, class Pause, class Allocate>
int readResponse(Socket &socket, Reply &reply, Clock clock, Pause pause, Allocate allocate,
                 int maxBody = 65536, bool allowNoData = false) {
    char header[512];
    uint32_t start = clock();
    size_t used = 0, headerBytes = 0;
    int status = 0, size = -1, received = 0;
    bool body = false, liveMode = false, knownStatus = false;
    while (clock() - start < 3500) {
        int ready = socket.available();
        if (!ready) {
            if (!socket.connected())
                break;
            pause(2);
            continue;
        }
        if (body) {
            int n = socket.read((uint8_t *)reply.body + received, std::min(ready, size - received));
            if (n <= 0)
                break;
            received += n;
            if (received == size) {
                reply.size = size;
                return 200;
            }
            continue;
        }
        int ch = socket.read();
        if (ch < 0 || ++headerBytes > 4096)
            return -2;
        if (ch != '\n') {
            if (ch != '\r') {
                if (!ch || used + 1 >= sizeof header)
                    return -2;
                header[used++] = ch;
            }
            continue;
        }
        header[used] = 0;
        if (!status) {
            if (sscanf(header, "HTTP/1.%*d %d", &status) != 1)
                return -2;
            if (status != 200)
                return status;
        } else if (!used) {
            if (!liveMode || !knownStatus || size <= 0 || size > maxBody)
                return -2;
            reply.body = allocate(size);
            if (!reply.body)
                return -2;
            body = true;
        } else if (!comparePrefix(header, "Content-Length:", 15)) {
            char *end = nullptr;
            long n = strtol(header + 15, &end, 10);
            if (size != -1 || *end || n <= 0 || n > maxBody)
                return -2;
            size = n;
        } else if (!comparePrefix(header, "X-Nivea-Mode:", 13)) {
            if (liveMode || compareLine(header, "X-Nivea-Mode: live"))
                return -2;
            liveMode = true;
        } else if (!comparePrefix(header, "X-Nivea-Status:", 15)) {
            if (knownStatus)
                return -2;
            reply.online = !compareLine(header, "X-Nivea-Status: live");
            reply.stale = !compareLine(header, "X-Nivea-Status: stale");
            knownStatus =
                reply.online || reply.stale || !compareLine(header, "X-Nivea-Status: cached") ||
                (allowNoData && !compareLine(header, "X-Nivea-Status: no_data"));
            if (!knownStatus)
                return -2;
        } else if (!comparePrefix(header, "Transfer-Encoding:", 18))
            return -2;
        used = 0;
    }
    return -1;
}
} // namespace BridgeClient
