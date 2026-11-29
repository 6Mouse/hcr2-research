#pragma once

struct ChainTrack;
struct ChainTrackViewportSize;

extern "C" void chainTrackUpdateVertices(ChainTrack* track, bool rebuild);
extern "C" void chainTrackOnScreenResize(ChainTrack* track, const ChainTrackViewportSize* size);
extern "C" void chainTrackSyncPhysicsTransform(ChainTrack* track, float deltaSeconds);
