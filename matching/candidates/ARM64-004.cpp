#include <hcr2/ramped-range.hpp>

extern "C" float getRampedWeight(float weight, float position, const RampedRange* range) {
    if (range->ramp_up_start >= 0.0f) {
        if (range->ramp_up_start > position) {
            return 0.0f;
        }
    } else if (range->lower_plateau >= 0.0f && range->lower_plateau > position) {
        return 0.0f;
    }

    if (range->ramp_down_end >= 0.0f) {
        if (range->ramp_down_end < position) {
            return 0.0f;
        }
    } else if (range->upper_plateau >= 0.0f && range->upper_plateau < position) {
        return 0.0f;
    }

    if (range->ramp_up_start >= 0.0f && range->lower_plateau > position) {
        return ((position - range->ramp_up_start) / (range->lower_plateau - range->ramp_up_start)) * weight;
    }
    if (range->ramp_down_end >= 0.0f && range->upper_plateau >= 0.0f && range->upper_plateau < position) {
        return (1.0f - (position - range->upper_plateau) / (range->ramp_down_end - range->upper_plateau)) * weight;
    }
    return weight;
}
