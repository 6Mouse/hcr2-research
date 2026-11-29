#include <hcr2/display-layout.hpp>

extern "C" bool isWideLayout() {
    return hcr2GetAspectRatio() > 2.0f;
}
