# Ramped-weight helper

The symbol `_ZN5Utils15getRampedWeightEff11RampedRange` in HCR2 1.7.0 ARMv7 identifies the older `Utils::getRampedWeight(float, float, RampedRange)` routine. Its distinctive range checks and ramp calculations correspond to ARM64 task `ARM64-004`. The ARM64 body also matches the corresponding 1.76.0 analysis range. The 1.76.1 source filename and exact symbol are unknown.

Include `<hcr2/ramped-range.hpp>`. The 1.76.1 ARM64 body takes the weight and position in `s0` and `s1`, reads four 32-bit floats through `x0`, and returns a float in `s0`. The shared header records the observed layout and uses inferred field names. The historical ARMv7 declaration is evidence for identification. The ARM64 candidate uses the calling convention described here.

The reference sets up its frame pointer before loading the first bound. With the default LLVM scheduler after register allocation, the pinned compiler places that load between the two frame setup instructions. Disabling that scheduling pass for this task preserves the observed order and makes the complete 220-byte body match. The reference offset, byte count, and SHA-256 are checked as before.
