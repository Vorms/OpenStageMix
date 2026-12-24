#include "playout_engine.h"

PlayoutEngine::PlayoutEngine(const StreamFormat& format, JitterBuffer& buffer, LevelMeter& meter)
    : format_(format), buffer_(buffer), meter_(meter), block_(format.samplesPerPacket()) {}

void PlayoutEngine::start(int64_t nowUs) {
    startUs_ = nowUs;
    playedPackets_ = 0;
}

void PlayoutEngine::advanceTo(int64_t nowUs) {
    // Calcul depuis le départ, et non d'un réveil à l'autre : les arrondis ne
    // s'accumulent pas, même avec des paquets de 333,33 µs.
    const int64_t dueFrames = (nowUs - startUs_) * format_.sampleRateHz / 1'000'000;
    const int64_t duePackets = dueFrames / format_.framesPerPacket;

    for (; playedPackets_ < duePackets; ++playedPackets_) {
        // Les silences dus aux trous sont mesurés aussi : c'est ce qu'on entendrait.
        if (buffer_.pop(block_.data()) != JitterBuffer::PopResult::NotPlaying)
            meter_.process(block_.data());
    }
}
