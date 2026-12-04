#pragma once
namespace BridgeClient {
// A send attempt must yield while the FIFO is full. The producer retains the
// response and cannot fetch another one until ownership transfers exactly once.
template<class Send, class Waiting>
void deliver(Send send, Waiting waiting) {
    if (!send()) {
        waiting();
        while (!send()) {
            // The device send blocks for one bounded RTOS interval per attempt.
        }
    }
}
}
