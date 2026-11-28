#pragma once

#include <stddef.h>

// Field names are inferred from the ARM64 loads and arithmetic.
struct RampedRange {
    float lower_plateau;
    float upper_plateau;
    float ramp_up_start;
    float ramp_down_end;
};

static_assert(sizeof(RampedRange) == 16);
static_assert(offsetof(RampedRange, lower_plateau) == 0);
static_assert(offsetof(RampedRange, upper_plateau) == 4);
static_assert(offsetof(RampedRange, ramp_up_start) == 8);
static_assert(offsetof(RampedRange, ramp_down_end) == 12);

extern "C" float getRampedWeight(float weight, float position, const RampedRange* range);
