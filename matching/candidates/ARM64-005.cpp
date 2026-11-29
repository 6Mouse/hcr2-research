#include <hcr2/display-layout.hpp>

extern "C" bool isNarrowLayout() {
    return hcr2GetAspectRatio() < 1.5f;
}
