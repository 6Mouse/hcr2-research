# Random threshold

The 52-byte HCR2 1.76.1 ARM64 routine at `0x1cbc5c8` calls the random generator once, converts the draw to a float scaled by `2⁻³²`, adds the lower bound of `0.0f`, and compares with the input threshold. Equality returns true. The HCR2 1.7.0 ARMv7 overload `Utils::Random::operator()(float)` uses the same inclusive comparison on a draw from its companion two-float overload.

Use `<hcr2/random-chance.hpp>` for the inferred declarations. The generator's state layout is opaque to this routine. The verifier pins the generator call and the scheduling setting that keeps the reference's comparison ahead of frame teardown.
