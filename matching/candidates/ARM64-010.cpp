#include <hcr2/terrain-block-geometry.hpp>

extern "C" float terrainBlockWidth(const TerrainBlockGeometry* block) {
    return block->width;
}

