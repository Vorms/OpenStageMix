#include "rtp_session.h"

#include <algorithm>

namespace {

// Un émetteur muet pendant cette durée est considéré comme arrêté.
constexpr int64_t kSourceTimeoutUs = 1'000'000;

}  // namespace

RtpSession::RtpSession(const StreamFormat& format, uint8_t payloadType, JitterBuffer& buffer)
    : format_(format),
      payloadType_(payloadType),
      buffer_(buffer),
      decoded_(format.samplesPerPacket()) {}

void RtpSession::handleDatagram(const uint8_t* data, size_t size, int64_t nowUs) {
    RtpPacket packet;
    if (!packet.parse(data, size)) {
        recordRejection(Rejection::NotRtp, 0);
        return;
    }
    const Rejection rejection = validate(packet, nowUs);
    if (rejection != Rejection::None) {
        recordRejection(rejection, packet.payloadSize());
        return;
    }

    if (hasSource_ && packet.ssrc() != source_) buffer_.restart();  // nouvel émetteur
    recordArrival(packet, nowUs);
    decodePcm(packet.payload(), format_, decoded_.data());
    buffer_.push(packet.sequence(), decoded_.data());
}

RtpSession::Rejection RtpSession::validate(const RtpPacket& packet, int64_t nowUs) {
    if (packet.payloadType() != payloadType_) return Rejection::WrongPayloadType;
    if (packet.payloadSize() != format_.payloadBytes()) return Rejection::WrongSize;

    // Mélanger deux émetteurs donnerait du bruit : on garde le premier tant qu'il parle.
    const bool sourceActive = hasSource_ && nowUs - lastArrivalUs_ < kSourceTimeoutUs;
    if (sourceActive && packet.ssrc() != source_) return Rejection::OtherSource;
    return Rejection::None;
}

void RtpSession::recordArrival(const RtpPacket& packet, int64_t nowUs) {
    const int64_t gapUs = nowUs - lastArrivalUs_;
    // Une pause plus longue est un arrêt du simulateur, pas une irrégularité du réseau.
    if (hasSource_ && gapUs < kSourceTimeoutUs) {
        std::lock_guard<std::mutex> lock(mutex_);
        stats_.maxGapMs = std::max(stats_.maxGapMs, gapUs / 1000.0f);
    }
    hasSource_ = true;
    source_ = packet.ssrc();
    lastArrivalUs_ = nowUs;
}

void RtpSession::recordRejection(Rejection reason, size_t payloadSize) {
    std::lock_guard<std::mutex> lock(mutex_);
    ++stats_.rejected;
    stats_.lastRejection = reason;
    if (reason == Rejection::WrongSize) stats_.lastPayloadSize = payloadSize;
}

RtpSession::Stats RtpSession::takeStats() {
    std::lock_guard<std::mutex> lock(mutex_);
    const Stats stats = stats_;
    stats_.maxGapMs = 0;
    return stats;
}
