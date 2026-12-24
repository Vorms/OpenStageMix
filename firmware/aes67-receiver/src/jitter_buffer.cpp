#include "jitter_buffer.h"

#include <algorithm>
#include <cassert>

namespace {

// Écart signé entre deux numéros de séquence. Reste juste quand le compteur
// de 16 bits repasse de 65535 à 0 (toutes les 65 s avec des paquets de 1 ms).
int sequenceDistance(uint16_t from, uint16_t to) { return int16_t(uint16_t(to - from)); }

}  // namespace

JitterBuffer::JitterBuffer(const StreamFormat& format, size_t capacityPackets, size_t reservePackets)
    : capacity_(capacityPackets),
      reserveTarget_(reservePackets),
      samplesPerPacket_(format.samplesPerPacket()),
      packetMs_(format.packetMs()),
      slots_(capacityPackets),
      samples_(capacityPackets * format.samplesPerPacket()) {
    // Une puissance de 2 garde « sequence % capacity » continu au passage de 65535 à 0.
    assert(capacity_ > 0 && (capacity_ & (capacity_ - 1)) == 0 && capacity_ <= 16384);
    assert(reserveTarget_ >= 1 && reserveTarget_ <= capacity_);
}

void JitterBuffer::push(uint16_t sequence, const int32_t* samples) {
    std::lock_guard<std::mutex> lock(mutex_);
    const int capacity = int(capacity_);

    if (state_ != State::Waiting) {
        const int ahead = sequenceDistance(nextSequence_, sequence);
        if (ahead >= capacity || ahead < -capacity) {
            // Numéro sans rapport avec la file : la source a redémarré ou sauté.
            restartLocked();
        } else if (ahead < 0) {
            const int span = sequenceDistance(sequence, highestSequence_) + 1;
            if (state_ == State::Playing || span > capacity) {
                acceptLatePacketLocked(sequence);
                return;
            }
            // Désordre avant le début de la lecture : on commence plus tôt. Tous les
            // numéros ajoutés manquent, sauf celui que countArrivalLocked() retirera.
            nextSequence_ = sequence;
            counters_.lost += uint32_t(-ahead);
        }
    }

    if (state_ == State::Waiting) {
        state_ = State::Filling;
        nextSequence_ = sequence;
        highestSequence_ = uint16_t(sequence - 1);
    }

    Slot& slot = slotFor(sequence);
    if (slot.content == Slot::Content::Ready && slot.sequence == sequence) {
        ++counters_.duplicates;
        return;
    }
    slot.sequence = sequence;
    slot.content = Slot::Content::Ready;
    std::copy_n(samples, samplesPerPacket_, samplesFor(sequence));
    countArrivalLocked(sequence);

    if (state_ == State::Filling && reservePacketsLocked() >= int(reserveTarget_))
        state_ = State::Playing;
}

JitterBuffer::PopResult JitterBuffer::pop(int32_t* out) {
    std::lock_guard<std::mutex> lock(mutex_);
    if (state_ != State::Playing) {
        std::fill_n(out, samplesPerPacket_, 0);
        return PopResult::NotPlaying;
    }

    measureReserveLocked();
    const uint16_t sequence = nextSequence_++;
    Slot& slot = slotFor(sequence);

    if (slot.content == Slot::Content::Ready && slot.sequence == sequence) {
        std::copy_n(samplesFor(sequence), samplesPerPacket_, out);
        slot.content = Slot::Content::Consumed;
        emptyInARow_ = 0;
        return PopResult::Played;
    }

    // Le temps continue d'avancer même sans paquet : la latence reste constante.
    std::fill_n(out, samplesPerPacket_, 0);
    ++counters_.empty;
    // Après une file entière de silence, la source est arrêtée ou trop décalée :
    // on refait la réserve au lieu d'attendre indéfiniment.
    if (++emptyInARow_ >= capacity_) restartLocked();
    return PopResult::Missing;
}

void JitterBuffer::restart() {
    std::lock_guard<std::mutex> lock(mutex_);
    if (state_ != State::Waiting) restartLocked();
}

JitterBuffer::Stats JitterBuffer::takeStats() {
    std::lock_guard<std::mutex> lock(mutex_);
    Stats stats = counters_;
    stats.state = state_;
    if (reserveCount_ > 0) {
        stats.reserveMinMs = reserveMin_ * packetMs_;
        stats.reserveAvgMs = float(reserveSum_) / reserveCount_ * packetMs_;
        stats.reserveMaxMs = reserveMax_ * packetMs_;
    }
    reserveCount_ = 0;
    reserveSum_ = 0;
    return stats;
}

void JitterBuffer::restartLocked() {
    std::fill(slots_.begin(), slots_.end(), Slot{});
    state_ = State::Waiting;
    emptyInARow_ = 0;
    ++counters_.restarts;
}

void JitterBuffer::acceptLatePacketLocked(uint16_t sequence) {
    Slot& slot = slotFor(sequence);
    if (slot.sequence == sequence && slot.content != Slot::Content::None) {
        ++counters_.duplicates;  // copie d'un paquet déjà joué
        return;
    }
    // Trop tard pour le jouer, mais il n'est pas perdu.
    ++counters_.late;
    countArrivalLocked(sequence);
    if (slot.content != Slot::Content::Ready) {
        slot.sequence = sequence;
        slot.content = Slot::Content::Consumed;
    }
}

// Tient le compte des perdus : un saut dans les numéros en ajoute, l'arrivée
// d'un paquet qu'on croyait perdu en retire un.
void JitterBuffer::countArrivalLocked(uint16_t sequence) {
    ++counters_.received;
    const int advance = sequenceDistance(highestSequence_, sequence);
    if (advance > 0) {
        counters_.lost += uint32_t(advance - 1);
        highestSequence_ = sequence;
    } else if (counters_.lost > 0) {
        --counters_.lost;
    }
}

int JitterBuffer::reservePacketsLocked() const {
    return std::max(0, sequenceDistance(nextSequence_, highestSequence_) + 1);
}

void JitterBuffer::measureReserveLocked() {
    const int reserve = reservePacketsLocked();
    reserveMin_ = reserveCount_ == 0 ? reserve : std::min(reserveMin_, reserve);
    reserveMax_ = reserveCount_ == 0 ? reserve : std::max(reserveMax_, reserve);
    reserveSum_ += reserve;
    ++reserveCount_;
}
