#include <hcr2/chain-track-vertices.hpp>

extern `C` void chainTrackOnScreenResize(ChainTrack* track, const ChainTrackViewportSize* size) {
    chainTrackUpdateVertices(track, true);
}

