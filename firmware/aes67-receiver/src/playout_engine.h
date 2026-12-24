// Lecture au rythme de l'horloge locale, sans convertisseur audio (DAC).
//
// Calcule combien de paquets auraient dû être joués depuis le départ, et les sort
// de la file. Plus tard, le DAC I2S donnera le rythme à la place de cette horloge :
// l'écriture I2S attend d'elle-même que le matériel ait besoin de son.
#pragma once
#include <cstdint>
#include <vector>

#include "jitter_buffer.h"
#include "level_meter.h"
#include "stream_format.h"

class PlayoutEngine {
public:
    PlayoutEngine(const StreamFormat& format, JitterBuffer& buffer, LevelMeter& meter);

    void start(int64_t nowUs);

    // Joue tous les paquets dus jusqu'à nowUs (en microsecondes).
    void advanceTo(int64_t nowUs);

private:
    const StreamFormat   format_;
    JitterBuffer&        buffer_;
    LevelMeter&          meter_;
    std::vector<int32_t> block_;
    int64_t              startUs_ = 0;
    int64_t              playedPackets_ = 0;
};
