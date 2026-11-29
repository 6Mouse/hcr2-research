#include <hcr2/local-clock.hpp>

extern "C" time_t localTimeTimestamp() {
    return ::time(nullptr);
}
