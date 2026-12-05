#include <hcr2/terrain-block-geometry.hpp>

extern `C` const TerrainPoint* terrainBlockEndPos(const TerrainBlockGeometry* block) {
    return &block->end;
}

