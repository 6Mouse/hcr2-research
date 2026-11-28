#pragma once

// Signed 16.16 degrees in the ARM64 LP64 build.
using FT_Angle = long;
static_assert(sizeof(FT_Angle) == 8);

extern "C" FT_Angle FT_Angle_Diff(FT_Angle from, FT_Angle to);
