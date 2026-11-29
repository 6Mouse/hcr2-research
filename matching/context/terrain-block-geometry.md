# Terrain block geometry accessors

The HCR2 1.76.1 ARM64 `TerrainBlock` vtable at `0x22e26d0` references these three 20-byte routines. Slots 165 and 166 return addresses of the two points. Slot 179 returns the stored width. The constructor at `0x1289310` initializes both points and the width, then uses start X plus width to set end X. The historical HCR2 1.7.0 `TerrainBlock::getStartPos`, `getEndPos`, and `getWidth` symbols provide corroborating names.

Use `<hcr2/terrain-block-geometry.hpp>` for the shared layout. The `block` argument refers to a valid object. The point getters return addresses inside that object. The width getter reads the stored scalar even if it differs from the current difference between the points. Each function is self-contained and has no relocations. The declarations represent the observed ARM64 calling convention.
