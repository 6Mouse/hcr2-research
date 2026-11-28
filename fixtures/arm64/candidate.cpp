#include <hcr2_smoke.hpp>

extern "C" unsigned hcr2_fixture(unsigned lhs, unsigned rhs) {
    const hcr2_smoke::Inputs inputs{lhs, rhs};
    const unsigned mixed = inputs.lhs ^ (inputs.rhs + hcr2_smoke::input_bias);
    return mixed + (mixed << 5);
}
