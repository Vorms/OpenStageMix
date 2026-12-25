// Traitement d'un datagramme UDP : vérification RTP, décodage, rangement dans la file.
#pragma once
#include <cstddef>
#include <cstdint>
#include <mutex>
#include <vector>

#include "jitter_buffer.h"
#include "rtp_packet.h"
#include "stream_format.h"

class RtpSession {
public:
    enum class Rejection {
        None,
        NotRtp,            // ce n'est pas du RTP
        WrongPayloadType,  // autre numéro de format
        WrongSize,         // réglages différents entre le simulateur et config.h
        OtherSource,       // un autre émetteur est déjà écouté
    };

    struct Stats {
        uint32_t  rejected;         // paquets refusés depuis le démarrage
        Rejection lastRejection;    // raison du dernier refus
        size_t    lastPayloadSize;  // taille du son dans le dernier paquet de mauvaise taille
        float     maxGapMs;         // plus long silence entre deux paquets, depuis le dernier takeStats()
    };

    RtpSession(const StreamFormat& format, uint8_t payloadType, JitterBuffer& buffer);

    // nowUs : heure d'arrivée, en microsecondes.
    void handleDatagram(const uint8_t* data, size_t size, int64_t nowUs);

    Stats takeStats();

private:
    Rejection validate(const RtpPacket& packet, int64_t nowUs);
    void      recordArrival(const RtpPacket& packet, int64_t nowUs);
    void      recordRejection(Rejection reason, size_t payloadSize);

    const StreamFormat   format_;
    const uint8_t        payloadType_;
    JitterBuffer&        buffer_;
    std::vector<int32_t> decoded_;

    // Utilisés seulement par la tâche qui appelle handleDatagram()
    bool     hasSource_ = false;
    uint32_t source_ = 0;  // SSRC de l'émetteur écouté
    int64_t  lastArrivalUs_ = 0;

    std::mutex mutex_;  // protège stats_
    Stats      stats_ = {};
};
