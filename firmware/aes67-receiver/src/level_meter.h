// Mesure du son décodé : niveau de crête et fréquence de chaque canal.
//
// Sert à vérifier le décodage sans rien écouter. Le simulateur envoie une
// sinusoïde différente par canal (400 Hz, 500 Hz, 600 Hz...) à -30 dBFS : un
// mauvais ordre d'octets ou de canaux se voit tout de suite.
#pragma once
#include <cstddef>
#include <cstdint>
#include <mutex>
#include <vector>

#include "stream_format.h"

class LevelMeter {
public:
    struct Reading {
        float peakDbfs;     // 0 = maximum numérique ; -200 = silence total
        float frequencyHz;  // valable pour un son pur, à 1 Hz près sur une seconde
    };

    explicit LevelMeter(const StreamFormat& format);

    // Analyse un paquet décodé (échantillons entrelacés, calés à gauche).
    void process(const int32_t* samples);

    // Lit la mesure d'un canal (0 = premier) et la recommence.
    Reading takeReading(size_t channel);

private:
    struct Channel {
        uint32_t peak = 0;
        uint32_t frames = 0;
        uint32_t risingCrossings = 0;  // passages du négatif au positif : un par période
        bool     wasNegative = false;
    };

    const StreamFormat   format_;
    std::mutex           mutex_;
    std::vector<Channel> channels_;
};
