#include <hcr2/terrain-block-geometry.hpp>

extern `C` const TerrainPoint* terrainBlockStartPos(const TerrainBlockGeometry* block) {
    return &block->start;
}

