# Chain track vertex updates

The HCR2 1.76.1 ARM64 `ChainTrack` vtable at `0x22b0920` points from slots 165 and 167 to the resize and transform synchronization wrappers. The corresponding HCR2 1.7.0 symbols `ChainTrack::onScreenResize`, `ChainTrack::syncPhysicsTransform`, and `ChainTrack::updateVertices` clarify the roles of the two callers and their shared destination.

Use `<hcr2/chain-track-vertices.hpp>` for the inferred declarations. Resize forwards the track with the rebuild flag set. Transform synchronization forwards it with the flag clear. Both pass the track through unchanged, ignore their second argument, and make a single tail call to the vertex updater. The verifier resolves the tail call to `0xf34e9c`.
