// Description du son transporté : fréquence, canaux, résolution, taille des paquets.
#pragma once
#include <cstddef>
#include <cstdint>

// Une « trame » (frame) contient un échantillon de chaque canal, au même instant.
struct StreamFormat {
    uint32_t sampleRateHz;
    uint16_t channels;
    uint16_t bitsPerSample;
    uint16_t framesPerPacket;

    constexpr size_t samplesPerPacket() const { return size_t(framesPerPacket) * channels; }
    constexpr size_t payloadBytes() const { return samplesPerPacket() * (bitsPerSample / 8); }
    constexpr float  packetMs() const { return 1000.0f * framesPerPacket / sampleRateHz; }

    // Nombre de paquets couvrant au moins cette durée.
    constexpr size_t packetsForMs(uint32_t ms) const {
        const uint64_t frames = uint64_t(ms) * sampleRateHz;
        const uint64_t perPacket = uint64_t(framesPerPacket) * 1000;
        return size_t((frames + perPacket - 1) / perPacket);
    }
};
