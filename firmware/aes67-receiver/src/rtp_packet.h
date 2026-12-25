// Lecture d'un paquet RTP (RFC 3550) et de ses échantillons L16 ou L24.
#pragma once
#include <cstddef>
#include <cstdint>

#include "stream_format.h"

// Vue sur un paquet reçu. Ne copie rien : le tampon d'origine doit rester valide.
class RtpPacket {
public:
    // Analyse l'en-tête. Retourne false si ce n'est pas un paquet RTP valide.
    bool parse(const uint8_t* data, size_t size);

    uint8_t  payloadType() const { return payloadType_; }
    uint16_t sequence() const { return sequence_; }    // +1 par paquet
    uint32_t timestamp() const { return timestamp_; }  // +1 par trame
    uint32_t ssrc() const { return ssrc_; }            // identité de la source

    const uint8_t* payload() const { return payload_; }
    size_t         payloadSize() const { return payloadSize_; }

private:
    uint8_t        payloadType_ = 0;
    uint16_t       sequence_ = 0;
    uint32_t       timestamp_ = 0;
    uint32_t       ssrc_ = 0;
    const uint8_t* payload_ = nullptr;
    size_t         payloadSize_ = 0;
};

// Convertit les échantillons du réseau (octet de poids fort en premier) en int32_t
// calés à gauche. Le L16 et le L24 ont ainsi la même échelle, celle qu'attend
// l'I2S 32 bits. `out` doit pouvoir recevoir format.samplesPerPacket() valeurs.
void decodePcm(const uint8_t* payload, const StreamFormat& format, int32_t* out);
