#include <hcr2/chain-track-vertices.hpp>

extern `C` void chainTrackSyncPhysicsTransform(ChainTrack* track, float deltaSeconds) {
    chainTrackUpdateVertices(track, false);
}

