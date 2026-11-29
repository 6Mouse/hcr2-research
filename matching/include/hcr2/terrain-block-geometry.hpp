#pragma once

#include <cstddef>

struct TerrainPoint {
    float x;
    float y;
};

// Models the fields accessed by these routines through the width member.
struct TerrainBlockGeometry {
    std::byte beforeStart[0x358];
    TerrainPoint start;
    TerrainPoint end;
    std::byte beforeWidth[0x5bc - 0x368];
    float width;
};

static_assert(sizeof(TerrainPoint) == 8);
static_assert(offsetof(TerrainBlockGeometry, start) == 0x358);
static_assert(offsetof(TerrainBlockGeometry, end) == 0x360);
static_assert(offsetof(TerrainBlockGeometry, width) == 0x5bc);

extern "C" float terrainBlockWidth(const TerrainBlockGeometry* block);
extern "C" const TerrainPoint* terrainBlockStartPos(const TerrainBlockGeometry* block);
extern "C" const TerrainPoint* terrainBlockEndPos(const TerrainBlockGeometry* block);
