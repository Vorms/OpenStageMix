#include "level_meter.h"

#include <algorithm>
#include <cmath>

namespace {

constexpr float kFullScale = 2147483648.0f;  // 2^31
constexpr float kSilenceDbfs = -200.0f;

uint32_t magnitude(int32_t sample) {
    return sample < 0 ? 0u - uint32_t(sample) : uint32_t(sample);
}

}  // namespace

LevelMeter::LevelMeter(const StreamFormat& format) : format_(format), channels_(format.channels) {}

void LevelMeter::process(const int32_t* samples) {
    std::lock_guard<std::mutex> lock(mutex_);
    for (size_t frame = 0; frame < format_.framesPerPacket; ++frame) {
        for (Channel& channel : channels_) {
            const int32_t sample = *samples++;
            channel.peak = std::max(channel.peak, magnitude(sample));
            channel.risingCrossings += channel.wasNegative && sample >= 0;
            channel.wasNegative = sample < 0;
            ++channel.frames;
        }
    }
}

LevelMeter::Reading LevelMeter::takeReading(size_t index) {
    std::lock_guard<std::mutex> lock(mutex_);
    Channel& channel = channels_.at(index);

    Reading reading = {kSilenceDbfs, 0.0f};
    if (channel.peak > 0) reading.peakDbfs = 20.0f * std::log10(channel.peak / kFullScale);
    if (channel.frames > 0)
        reading.frequencyHz =
            float(channel.risingCrossings) * format_.sampleRateHz / channel.frames;

    channel.peak = 0;
    channel.frames = 0;
    channel.risingCrossings = 0;
    return reading;
}
