#pragma once

// The enrolled routines use the ARM64 LP64 definitions.
using FT_Long = long;
using FT_Fixed = FT_Long;
static_assert(sizeof(FT_Fixed) == 8);

extern "C" FT_Fixed FT_FloorFix(FT_Fixed value);
extern "C" FT_Fixed FT_CeilFix(FT_Fixed value);
extern "C" FT_Fixed FT_RoundFix(FT_Fixed value);
extern "C" FT_Long FT_MulFix(FT_Long a, FT_Long b);
extern "C" FT_Long FT_DivFix(FT_Long a, FT_Long b);
extern "C" FT_Long FT_MulDiv(FT_Long a, FT_Long b, FT_Long c);
extern "C" FT_Long FT_MulDiv_No_Round(FT_Long a, FT_Long b, FT_Long c);
