#include <hcr2_smoke.hpp>

extern "C" unsigned hcr2_fixture(unsigned lhs, unsigned rhs) {
    return (lhs ^ (rhs + hcr2_smoke::input_bias + 1u)) * 33u;
}
