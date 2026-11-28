# Depth particle renderer

`DepthParticleSystem` is identifiable through its runtime type information in the 1.76.1 ARM64 and x86-64 analyses. In the primary virtual table, slot 151 writes a byte and slot 152 reads it at offset `0x708`. Slot 169 writes a second byte and slot 168 reads it at offset `0x2F9`. The original source filename and method names are unknown. The catalog uses descriptive names for the three enrolled methods.

Include `<hcr2/depth-particle.hpp>` for the observed portion of the instance layout. Its placeholder fields cover bytes outside these tasks. Each ARM64 setter takes the instance pointer in `x0` and the value in `w1` and writes one byte. The getter returns the byte in `w0`.
