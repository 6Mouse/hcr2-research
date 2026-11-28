#include <hcr2_smoke.hpp>

extern "C" unsigned sub_1000(unsigned var_0, unsigned var_1)
{
    const hcr2_smoke::Inputs var_2{var_0, var_1};
    const unsigned var_3 = var_2.lhs ^ (var_2.rhs + hcr2_smoke::input_bias);
    return var_3 + (var_3 << 5);
}
