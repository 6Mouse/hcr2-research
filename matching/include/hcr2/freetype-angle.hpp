#pragma once

// Signed 16.16 degrees in the ARM64 LP64 build.
using FT_Angle = long;
static_assert(sizeof(FT_Angle) == 8);

// The ARM64 layout uses two signed LP64 components.
struct FT_Vector {
    long x;
    long y;
};

static_assert(sizeof(FT_Vector) == 16);

extern "C" FT_Angle FT_Angle_Diff(FT_Angle from, FT_Angle to);
extern "C" void FT_Vector_Rotate(FT_Vector* vector, FT_Angle angle);
extern "C" void FT_Vector_From_Polar(FT_Vector* vector, long length, FT_Angle angle);
