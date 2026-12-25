// Tests des classes sans matériel. Chaque test décrit une situation réelle du réseau.
#include <cmath>
#include <cstdio>
#include <cstring>
#include <vector>

#include "jitter_buffer.h"
#include "level_meter.h"
#include "monitor.h"
#include "playout_engine.h"
#include "rtp_packet.h"
#include "rtp_session.h"

namespace {

int failures = 0;

#define CHECK(condition)                                              \
    do {                                                              \
        if (!(condition)) {                                           \
            std::printf("ECHEC ligne %d : %s\n", __LINE__, #condition); \
            ++failures;                                               \
        }                                                             \
    } while (false)

using State = JitterBuffer::State;
using Pop = JitterBuffer::PopResult;

constexpr StreamFormat kStereo16 = {48000, 2, 16, 48};
constexpr StreamFormat kTiny = {48000, 1, 16, 48};  // paquets de 1 ms

// File de 16 cases, réserve de 4, dont chaque paquet contient son propre numéro.
struct BufferBench {
    JitterBuffer         buffer{kTiny, 16, 4};
    std::vector<int32_t> block = std::vector<int32_t>(kTiny.samplesPerPacket());

    void push(uint16_t sequence) {
        const std::vector<int32_t> samples(kTiny.samplesPerPacket(), int32_t(sequence) + 1);
        buffer.push(sequence, samples.data());
    }
    Pop pop() { return buffer.pop(block.data()); }
    bool popGives(uint16_t sequence) {
        return pop() == Pop::Played && block.front() == int32_t(sequence) + 1 &&
               block.back() == int32_t(sequence) + 1;
    }
    bool popIsSilent() { return pop() == Pop::Missing && block.front() == 0 && block.back() == 0; }
};

std::vector<uint8_t> makeRtp(uint16_t sequence, uint32_t ssrc, const std::vector<uint8_t>& payload) {
    std::vector<uint8_t> packet = {0x80, 96, uint8_t(sequence >> 8), uint8_t(sequence), 0, 0, 0, 1,
                                   uint8_t(ssrc >> 24), uint8_t(ssrc >> 16), uint8_t(ssrc >> 8),
                                   uint8_t(ssrc)};
    packet.insert(packet.end(), payload.begin(), payload.end());
    return packet;
}

void testRtpHeader() {
    const uint8_t packet[] = {0x80, 0xE0, 0x12, 0x34, 0x01, 0x02, 0x03, 0x04,
                              0x4F, 0x53, 0x00, 0x01, 0xAA, 0xBB};
    RtpPacket rtp;
    CHECK(rtp.parse(packet, sizeof(packet)));
    CHECK(rtp.payloadType() == 96);  // le bit « marqueur » est ignoré
    CHECK(rtp.sequence() == 0x1234);
    CHECK(rtp.timestamp() == 0x01020304);
    CHECK(rtp.ssrc() == 0x4F530001);
    CHECK(rtp.payloadSize() == 2 && rtp.payload()[0] == 0xAA);
    CHECK(!rtp.parse(packet, 11));  // tronqué
    const uint8_t wrongVersion[12] = {0x40};
    CHECK(!rtp.parse(wrongVersion, sizeof(wrongVersion)));
}

void testRtpOptionalFields() {
    // 1 CSRC, extension d'un mot, 2 octets de remplissage
    std::vector<uint8_t> packet = {0xB1, 96, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0,  9, 9, 9, 9,
                                   0, 0, 0, 1,  8, 8, 8, 8,  0x11, 0x22,  0, 2};
    RtpPacket rtp;
    CHECK(rtp.parse(packet.data(), packet.size()));
    CHECK(rtp.payloadSize() == 2 && rtp.payload()[0] == 0x11);
    for (size_t size = 0; size < 24; ++size) CHECK(!rtp.parse(packet.data(), size));
    packet.back() = 200;  // remplissage plus grand que le paquet
    CHECK(!rtp.parse(packet.data(), packet.size()));
}

void testPcmDecoding() {
    int32_t out[2];
    const uint8_t l16[] = {0x40, 0x01, 0xFF, 0xFF};
    decodePcm(l16, {48000, 2, 16, 1}, out);
    CHECK(out[0] == 0x40010000 && out[1] == -65536);
    const uint8_t l24[] = {0x40, 0x01, 0x02, 0x80, 0x00, 0x00};
    decodePcm(l24, {48000, 2, 24, 1}, out);
    CHECK(out[0] == 0x40010200 && out[1] == INT32_MIN);
}

void testWaitsForReserve() {
    BufferBench bench;
    CHECK(bench.pop() == Pop::NotPlaying);
    for (uint16_t s = 0; s < 3; ++s) bench.push(s);
    CHECK(bench.pop() == Pop::NotPlaying);
    bench.push(3);
    for (uint16_t s = 0; s < 4; ++s) CHECK(bench.popGives(s));
}

void testReordersAcrossWrap() {
    BufferBench bench;
    for (uint16_t s : {65533, 65535, 65534, 1, 0}) bench.push(s);
    for (uint16_t s : {65533, 65534, 65535, 0, 1}) CHECK(bench.popGives(s));
    const auto stats = bench.buffer.takeStats();
    CHECK(stats.received == 5 && stats.lost == 0 && stats.empty == 0);
}

void testFirstPacketOutOfOrder() {
    BufferBench bench;
    for (uint16_t s : {12, 10, 11, 13}) bench.push(s);
    for (uint16_t s = 10; s <= 13; ++s) CHECK(bench.popGives(s));
    CHECK(bench.buffer.takeStats().lost == 0);
}

void testLostLateAndDuplicate() {
    BufferBench bench;
    for (uint16_t s : {0, 1, 3, 4, 4, 5}) bench.push(s);
    CHECK(bench.popGives(0) && bench.popGives(1) && bench.popIsSilent() && bench.popGives(3));
    auto stats = bench.buffer.takeStats();
    CHECK(stats.lost == 1 && stats.late == 0 && stats.empty == 1 && stats.duplicates == 1);

    bench.push(2);  // arrive trop tard : en retard, donc plus perdu
    bench.push(2);  // et en double
    bench.push(3);  // double d'un paquet déjà joué
    stats = bench.buffer.takeStats();
    CHECK(stats.lost == 0 && stats.late == 1 && stats.empty == 1 && stats.duplicates == 3);
    CHECK(bench.popGives(4) && bench.popGives(5));
}

void testReserveMeasurement() {
    BufferBench bench;
    for (uint16_t s = 0; s < 6; ++s) bench.push(s);
    for (int i = 0; i < 3; ++i) bench.pop();  // réserve : 6, 5 puis 4 ms
    auto stats = bench.buffer.takeStats();
    CHECK(stats.reserveMinMs == 4 && stats.reserveAvgMs == 5 && stats.reserveMaxMs == 6);
    bench.pop();
    stats = bench.buffer.takeStats();  // nouvelle période de mesure
    CHECK(stats.reserveMinMs == 3 && stats.reserveMaxMs == 3);
}

void testShortStallKeepsLatency() {
    BufferBench bench;
    for (uint16_t s = 0; s < 4; ++s) bench.push(s);
    for (uint16_t s = 0; s < 4; ++s) CHECK(bench.popGives(s));
    for (int i = 0; i < 6; ++i) CHECK(bench.popIsSilent());  // réseau muet pendant 6 ms
    for (uint16_t s = 4; s < 14; ++s) bench.push(s);         // puis rafale
    for (uint16_t s = 10; s < 14; ++s) CHECK(bench.popGives(s));
    const auto stats = bench.buffer.takeStats();
    CHECK(stats.late == 6 && stats.lost == 0 && stats.empty == 6 && stats.restarts == 0);
}

void testStreamStopAndRestart() {
    BufferBench bench;
    for (uint16_t s = 0; s < 4; ++s) bench.push(s);
    for (int i = 0; i < 4 + 16; ++i) bench.pop();
    CHECK(bench.buffer.takeStats().state == State::Waiting);
    for (uint16_t s = 40000; s < 40004; ++s) bench.push(s);
    CHECK(bench.popGives(40000));
    const auto stats = bench.buffer.takeStats();
    CHECK(stats.restarts == 1 && stats.lost == 0);
}

void testSequenceJump() {
    BufferBench bench;
    for (uint16_t s = 0; s < 4; ++s) bench.push(s);
    CHECK(bench.popGives(0));
    for (uint16_t s = 5000; s < 5004; ++s) bench.push(s);  // l'ancien contenu est oublié
    CHECK(bench.popGives(5000));
    CHECK(bench.buffer.takeStats().restarts == 1);
}

void testSessionRejections() {
    JitterBuffer buffer(kStereo16, 64, 20);
    RtpSession   session(kStereo16, 96, buffer);
    const std::vector<uint8_t> good(kStereo16.payloadBytes()), shorter(96);
    auto send = [&](std::vector<uint8_t> packet, int64_t nowUs) {
        session.handleDatagram(packet.data(), packet.size(), nowUs);
        return session.takeStats();
    };
    auto stats = send(makeRtp(1, 7, good), 1000);
    CHECK(stats.rejected == 0);
    stats = send(makeRtp(2, 7, good), 4500);
    CHECK(std::abs(stats.maxGapMs - 3.5f) < 0.01f);
    stats = send(makeRtp(3, 7, shorter), 5000);
    CHECK(stats.rejected == 1 && stats.lastRejection == RtpSession::Rejection::WrongSize &&
          stats.lastPayloadSize == 96);
    stats = send(makeRtp(1, 8, good), 6000);
    CHECK(stats.lastRejection == RtpSession::Rejection::OtherSource);
    stats = send({1, 2, 3}, 7000);
    CHECK(stats.lastRejection == RtpSession::Rejection::NotRtp);
    CHECK(buffer.takeStats().received == 2);
    stats = send(makeRtp(1, 8, good), 2'000'000);  // la première source s'est tue
    CHECK(stats.rejected == 3 && buffer.takeStats().received == 3);
}

// Chaîne complète : une seconde de son, comme celui du simulateur, avec un retard variable.
void testWholeChain(const StreamFormat& format) {
    JitterBuffer  buffer(format, 256, format.packetsForMs(20));
    LevelMeter    meter(format);
    RtpSession    session(format, 96, buffer);
    PlayoutEngine engine(format, buffer, meter);
    Monitor       monitor(format, buffer, session, meter);

    const double amplitude = (std::pow(2.0, format.bitsPerSample - 1) - 1) * std::pow(10, -30 / 20.0);
    const int    packets = 2 * 48000 / format.framesPerPacket;
    const double packetUs = 1e6 * format.framesPerPacket / 48000;
    size_t       frame = 0;
    engine.start(0);
    for (int k = 0; k < packets; ++k) {
        std::vector<uint8_t> payload;
        for (int f = 0; f < format.framesPerPacket; ++f, ++frame)
            for (int c = 0; c < format.channels; ++c) {
                const double phase = 2 * 3.14159265358979 * (c + 4) * double(frame % 480) / 480;
                const auto   value = uint32_t(int32_t(std::lround(amplitude * std::sin(phase))));
                for (int shift = format.bitsPerSample - 8; shift >= 0; shift -= 8)
                    payload.push_back(uint8_t(value >> shift));
            }
        const int64_t nowUs = int64_t(k * packetUs) + (k * 7919) % 5000;  // jusqu'à 5 ms de gigue
        const auto    packet = makeRtp(uint16_t(65000 + k), 1, payload);
        session.handleDatagram(packet.data(), packet.size(), nowUs);
        engine.advanceTo(int64_t(k * packetUs));
        if (k == packets / 2) monitor.report(nowUs);  // une seconde pleine pour la mesure
    }
    const auto stats = buffer.takeStats();
    CHECK(stats.state == State::Playing && stats.lost == 0 && stats.empty == 0);
    CHECK(stats.received == uint32_t(packets));
    for (int c = 0; c < format.channels; ++c) {
        const auto reading = meter.takeReading(size_t(c));
        CHECK(std::abs(reading.peakDbfs + 30) < 0.1f);
        CHECK(std::abs(reading.frequencyHz - 100.0f * (c + 4)) < 1.5f);
    }
}

}  // namespace

int main() {
    testRtpHeader();
    testRtpOptionalFields();
    testPcmDecoding();
    testWaitsForReserve();
    testReordersAcrossWrap();
    testFirstPacketOutOfOrder();
    testLostLateAndDuplicate();
    testReserveMeasurement();
    testShortStallKeepsLatency();
    testStreamStopAndRestart();
    testSequenceJump();
    testSessionRejections();
    testWholeChain({48000, 2, 16, 48});
    testWholeChain({48000, 8, 24, 48});
    testWholeChain({48000, 2, 24, 16});  // paquets de 333 µs
    std::puts(failures ? "Des tests ont echoue." : "Tous les tests passent.");
    return failures ? 1 : 0;
}
