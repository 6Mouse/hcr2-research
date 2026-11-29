# Day timestamp

The HCR2 1.76.1 ARM64 unwind table records a 56-byte function at `0x1cbd448`. The relative-date formatter at `0x1c76a78` calls it before calculating the age shown with labels such as “Yesterday.” The function computes signed division by 86,400, truncating toward zero, then returns the whole-day count multiplied by 86,400. Its name is inferred. The 1.7.0 `Utils::getDayTimeStamp()` symbol uses an analogous calculation with the game clock as input.

Use `<hcr2/day-timestamp.hpp>` for the declaration. The reference establishes its frame pointer before setting up the division constant. The task retains that order with the pinned post-register-allocation scheduler setting.
