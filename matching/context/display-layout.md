# Narrow display layout

The HCR2 1.76.1 ARM64 unwind table records a 32-byte function at `0x1cbc978`. The function calls the width-to-height ratio helper at `0x1cbc8a4` and returns a boolean comparison with `1.5f`. The HCR2 1.7.0 ARMv7 symbol `Utils::getAspectRatio()` identifies the corresponding helper by its float division of display dimensions.

Use `<hcr2/display-layout.hpp>` for both declarations. The names in the header are inferred. The verifier resolves the candidate's call to the pinned helper location before comparing the code.
