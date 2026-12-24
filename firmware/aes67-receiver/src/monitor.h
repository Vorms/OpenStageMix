// Met en forme les mesures pour le port série. N'affiche rien elle-même, ce qui
// permet de l'utiliser aussi bien sur l'ESP32 que sur le PC.
#pragma once
#include <cstdint>
#include <string>

#include "jitter_buffer.h"
#include "level_meter.h"
#include "rtp_session.h"
#include "stream_format.h"

class Monitor {
public:
    Monitor(const StreamFormat& format, JitterBuffer& buffer, RtpSession& session, LevelMeter& meter);

    // Rapport depuis l'appel précédent. Texte sans accents : certaines consoles
    // Windows les affichent mal.
    std::string report(int64_t nowUs);

private:
    std::string describeRejections(const RtpSession::Stats& stats) const;
    std::string describeChannels();

    const StreamFormat format_;
    JitterBuffer&      buffer_;
    RtpSession&        session_;
    LevelMeter&        meter_;
    uint32_t           reportedRejections_ = 0;
};
