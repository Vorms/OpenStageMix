// File de réception (jitter buffer).
//
// Le réseau livre les paquets irrégulièrement, parfois en désordre. La file les
// range par numéro de séquence et garde une petite réserve, pour que la lecture
// en sorte un à intervalle parfaitement régulier.
//
//   réseau --push()--> [ 7 ][ 8 ][   ][ 10 ] --pop()--> lecture
//                              ^ le 9 manque : silence s'il n'arrive pas à temps
//
// push() et pop() peuvent être appelées par deux tâches différentes.
// Aucune mémoire n'est allouée après la construction.
#pragma once
#include <cstddef>
#include <cstdint>
#include <mutex>
#include <vector>

#include "stream_format.h"

class JitterBuffer {
public:
    enum class State {
        Waiting,  // aucun paquet reçu
        Filling,  // la réserve se remplit, la lecture n'a pas commencé
        Playing,  // lecture en cours
    };

    enum class PopResult {
        NotPlaying,  // rien à jouer : attente ou remplissage
        Played,      // un vrai paquet
        Missing,     // paquet absent au moment de le jouer : silence
    };

    struct Stats {
        State    state;
        // Compteurs depuis le démarrage
        uint32_t received;    // paquets uniques reçus
        uint32_t lost;        // numéros de séquence jamais arrivés
        uint32_t late;        // arrivés après leur moment de lecture
        uint32_t duplicates;  // reçus en double
        uint32_t empty;       // paquets remplacés par du silence (perdus ou en retard)
        uint32_t restarts;    // fois où la file a été vidée puis remplie de nouveau
        // Réserve mesurée avant chaque lecture, depuis le dernier takeStats()
        float    reserveMinMs, reserveAvgMs, reserveMaxMs;
    };

    // capacityPackets : puissance de 2. reservePackets : entre 1 et capacityPackets.
    JitterBuffer(const StreamFormat& format, size_t capacityPackets, size_t reservePackets);

    // Range un paquet déjà décodé (format.samplesPerPacket() échantillons).
    void push(uint16_t sequence, const int32_t* samples);

    // Sort le paquet suivant. Écrit toujours un paquet complet dans `out`,
    // du silence s'il n'y a rien à jouer.
    PopResult pop(int32_t* out);

    // Oublie le contenu, par exemple quand la source change.
    void restart();

    // Lit les compteurs et recommence la mesure min/moy/max de la réserve.
    Stats takeStats();

private:
    struct Slot {
        enum class Content : uint8_t { None, Ready, Consumed };
        uint16_t sequence = 0;
        Content  content = Content::None;
    };

    // Les méthodes « Locked » supposent que mutex_ est déjà pris.
    void     restartLocked();
    void     acceptLatePacketLocked(uint16_t sequence);
    void     countArrivalLocked(uint16_t sequence);
    int      reservePacketsLocked() const;
    void     measureReserveLocked();
    Slot&    slotFor(uint16_t sequence) { return slots_[sequence % capacity_]; }
    int32_t* samplesFor(uint16_t sequence) {
        return &samples_[(sequence % capacity_) * samplesPerPacket_];
    }

    const size_t capacity_;
    const size_t reserveTarget_;
    const size_t samplesPerPacket_;
    const float  packetMs_;

    std::mutex           mutex_;
    std::vector<Slot>    slots_;
    std::vector<int32_t> samples_;  // capacity_ paquets, les uns après les autres

    State    state_ = State::Waiting;
    uint16_t nextSequence_ = 0;     // prochain paquet à jouer
    uint16_t highestSequence_ = 0;  // paquet le plus récent
    size_t   emptyInARow_ = 0;

    Stats    counters_ = {};
    uint32_t reserveCount_ = 0;
    int64_t  reserveSum_ = 0;
    int      reserveMin_ = 0;
    int      reserveMax_ = 0;
};
