// Le même récepteur, sur PC Linux : seuls le socket et l'horloge changent.
//   pc_receiver <secondes> <port> <canaux> <bits> <trames par paquet> <reserve ms> [groupe multicast]
#include <arpa/inet.h>
#include <sys/socket.h>
#include <unistd.h>

#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <thread>

#include "monitor.h"
#include "playout_engine.h"

namespace {

constexpr size_t  kCapacityPackets = 256;
constexpr uint8_t kPayloadType = 96;

int64_t nowUs() {
    using namespace std::chrono;
    return duration_cast<microseconds>(steady_clock::now().time_since_epoch()).count();
}

int openSocket(uint16_t port, const char* group) {
    const int s = socket(AF_INET, SOCK_DGRAM, 0);
    sockaddr_in address = {};
    address.sin_family = AF_INET;
    address.sin_port = htons(port);
    address.sin_addr.s_addr = htonl(INADDR_ANY);
    const timeval timeout = {0, 100'000};  // pour pouvoir s'arrêter
    setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout));
    if (bind(s, reinterpret_cast<sockaddr*>(&address), sizeof(address)) != 0) return -1;
    if (group) {
        ip_mreq membership = {};
        membership.imr_multiaddr.s_addr = inet_addr(group);
        membership.imr_interface.s_addr = htonl(INADDR_LOOPBACK);
        if (setsockopt(s, IPPROTO_IP, IP_ADD_MEMBERSHIP, &membership, sizeof(membership)) != 0)
            return -1;
    }
    return s;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 7) {
        std::puts("pc_receiver <secondes> <port> <canaux> <bits> <trames> <reserve ms> [groupe]");
        return 2;
    }
    const int          seconds = std::atoi(argv[1]);
    const StreamFormat format = {48000, uint16_t(std::atoi(argv[3])), uint16_t(std::atoi(argv[4])),
                                 uint16_t(std::atoi(argv[5]))};
    const int s = openSocket(uint16_t(std::atoi(argv[2])), argc > 7 ? argv[7] : nullptr);
    if (s < 0) { std::perror("socket"); return 1; }

    JitterBuffer  buffer(format, kCapacityPackets, format.packetsForMs(uint32_t(std::atoi(argv[6]))));
    LevelMeter    meter(format);
    RtpSession    session(format, kPayloadType, buffer);
    PlayoutEngine engine(format, buffer, meter);
    Monitor       monitor(format, buffer, session, meter);

    std::atomic<bool> running{true};
    std::thread receiver([&] {
        uint8_t datagram[1500];
        while (running) {
            const ssize_t size = recv(s, datagram, sizeof(datagram), 0);
            if (size >= 0) session.handleDatagram(datagram, size_t(size), nowUs());
        }
    });
    std::thread playout([&] {
        engine.start(nowUs());
        while (running) {
            std::this_thread::sleep_for(std::chrono::milliseconds(1));
            engine.advanceTo(nowUs());
        }
    });

    const int64_t startUs = nowUs();
    for (int i = 0; i < seconds; ++i) {
        std::this_thread::sleep_for(std::chrono::seconds(1));
        std::fputs(monitor.report(nowUs() - startUs).c_str(), stdout);
        std::fflush(stdout);
    }
    running = false;
    receiver.join();
    playout.join();
    close(s);
}
