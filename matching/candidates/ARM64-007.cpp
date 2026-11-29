#include <hcr2/day-timestamp.hpp>

extern "C" long long truncateToDayTimestamp(long long timestamp) {
    constexpr long long secondsPerDay = 86400;
    return (timestamp / secondsPerDay) * secondsPerDay;
}
