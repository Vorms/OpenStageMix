#include "monitor.h"

#include <cinttypes>
#include <cstdarg>
#include <cstdio>

namespace {

// Comme printf, mais retourne le texte.
std::string format(const char* pattern, ...) {
    char text[256];
    va_list arguments;
    va_start(arguments, pattern);
    std::vsnprintf(text, sizeof(text), pattern, arguments);
    va_end(arguments);
    return text;
}

const char* stateName(JitterBuffer::State state) {
    switch (state) {
        case JitterBuffer::State::Waiting: return "ATTENTE";
        case JitterBuffer::State::Filling: return "REMPLISSAGE";
        case JitterBuffer::State::Playing: return "LECTURE";
    }
    return "?";
}

}  // namespace

Monitor::Monitor(const StreamFormat& format, JitterBuffer& buffer, RtpSession& session,
                 LevelMeter& meter)
    : format_(format), buffer_(buffer), session_(session), meter_(meter) {}

std::string Monitor::report(int64_t nowUs) {
    const JitterBuffer::Stats buffer = buffer_.takeStats();
    const RtpSession::Stats   session = session_.takeStats();

    std::string text = format("[%5" PRId64 " s] %s", nowUs / 1'000'000, stateName(buffer.state));
    if (buffer.state == JitterBuffer::State::Playing)
        text += format(" | reserve min/moy/max = %.1f/%.1f/%.1f ms | ecart max %.1f ms",
                       buffer.reserveMinMs, buffer.reserveAvgMs, buffer.reserveMaxMs,
                       session.maxGapMs);
    text += format(" | recus %" PRIu32 " | perdus %" PRIu32 " | retard %" PRIu32 " | vides %" PRIu32
                   " | doubles %" PRIu32 " | relances %" PRIu32 "\n",
                   buffer.received, buffer.lost, buffer.late, buffer.empty, buffer.duplicates,
                   buffer.restarts);
    const std::string channels = describeChannels();  // toujours lu, pour recommencer la mesure
    if (buffer.state == JitterBuffer::State::Playing) text += channels;
    text += describeRejections(session);
    reportedRejections_ = session.rejected;
    return text;
}

std::string Monitor::describeChannels() {
    std::string text = "          son :";
    for (size_t channel = 0; channel < format_.channels; ++channel) {
        const LevelMeter::Reading reading = meter_.takeReading(channel);
        text += format("%s canal %u = %.1f dBFS, %.0f Hz", channel == 0 ? "" : " |",
                       unsigned(channel + 1), reading.peakDbfs, reading.frequencyHz);
    }
    return text + "\n";
}

std::string Monitor::describeRejections(const RtpSession::Stats& stats) const {
    if (stats.rejected == reportedRejections_) return "";  // rien de nouveau

    std::string text = format("  ATTENTION : %" PRIu32 " paquets refuses. ",
                              stats.rejected - reportedRejections_);
    switch (stats.lastRejection) {
        case RtpSession::Rejection::NotRtp:
            text += "Ce n'est pas du RTP.";
            break;
        case RtpSession::Rejection::WrongPayloadType:
            text += "Numero de format RTP different de RTP_PAYLOAD_TYPE.";
            break;
        case RtpSession::Rejection::WrongSize:
            text += format("Son de %u octets recu, %u attendus : verifier --channels, --bits et "
                           "--packet-us avec config.h.",
                           unsigned(stats.lastPayloadSize), unsigned(format_.payloadBytes()));
            break;
        case RtpSession::Rejection::OtherSource:
            text += "Un deuxieme emetteur envoie sur le meme port.";
            break;
        case RtpSession::Rejection::None:
            break;
    }
    return text + "\n";
}
