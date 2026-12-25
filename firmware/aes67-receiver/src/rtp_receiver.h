// Tâche qui attend les datagrammes UDP et les confie à la session RTP.
#pragma once
#include <cstdint>
#include <vector>

#include "rtp_session.h"

class RtpReceiver {
public:
    RtpReceiver(RtpSession& session, size_t maxDatagramBytes);

    // Ouvre le port, s'abonne au groupe multicast et lance la tâche.
    // Le Wi-Fi doit déjà avoir une adresse IP.
    void begin(uint16_t port, const char* multicastGroup);

private:
    static void taskEntry(void* self);
    void        openSocket(uint16_t port, const char* multicastGroup);
    void        run();

    RtpSession&          session_;
    std::vector<uint8_t> datagram_;
    int                  socket_ = -1;
};
