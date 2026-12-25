#include "rtp_packet.h"

namespace {

constexpr size_t  kFixedHeaderBytes = 12;
constexpr uint8_t kRtpVersion = 2;

// Le réseau envoie l'octet de poids fort en premier (big-endian), l'ESP32 et le PC
// rangent les nombres dans l'autre sens.
uint16_t readBe16(const uint8_t* p) { return uint16_t(p[0] << 8 | p[1]); }
uint32_t readBe32(const uint8_t* p) { return uint32_t(readBe16(p)) << 16 | readBe16(p + 2); }

}  // namespace

bool RtpPacket::parse(const uint8_t* data, size_t size) {
    if (size < kFixedHeaderBytes || (data[0] >> 6) != kRtpVersion) return false;

    const bool   hasPadding = data[0] & 0x20;
    const bool   hasExtension = data[0] & 0x10;
    const size_t csrcCount = data[0] & 0x0F;

    // Champs facultatifs, absents du simulateur mais permis par la norme.
    size_t headerBytes = kFixedHeaderBytes + csrcCount * 4;
    if (hasExtension) {
        if (size < headerBytes + 4) return false;
        headerBytes += 4 + size_t(readBe16(data + headerBytes + 2)) * 4;
    }
    if (size < headerBytes) return false;

    size_t paddingBytes = 0;
    if (hasPadding) {
        paddingBytes = data[size - 1];  // le dernier octet donne la taille du remplissage
        if (paddingBytes == 0 || paddingBytes > size - headerBytes) return false;
    }

    payloadType_ = data[1] & 0x7F;
    sequence_ = readBe16(data + 2);
    timestamp_ = readBe32(data + 4);
    ssrc_ = readBe32(data + 8);
    payload_ = data + headerBytes;
    payloadSize_ = size - headerBytes - paddingBytes;
    return true;
}

void decodePcm(const uint8_t* payload, const StreamFormat& format, int32_t* out) {
    const size_t count = format.samplesPerPacket();
    if (format.bitsPerSample == 16) {
        for (size_t i = 0; i < count; ++i, payload += 2)
            out[i] = int32_t(uint32_t(payload[0]) << 24 | uint32_t(payload[1]) << 16);
    } else {
        for (size_t i = 0; i < count; ++i, payload += 3)
            out[i] = int32_t(uint32_t(payload[0]) << 24 | uint32_t(payload[1]) << 16 |
                             uint32_t(payload[2]) << 8);
    }
}
