#include <hcr2/random-chance.hpp>

extern "C" bool randomChance(RandomState* state, float probability) {
    constexpr float unitScale = 0x1p-32f;
    const float unit = static_cast<float>(nextRandomWord(state)) * unitScale;
    const float sample = unit + 0.0f;
    return sample <= probability;
}
