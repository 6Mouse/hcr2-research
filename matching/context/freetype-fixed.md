# FreeType fixed-point arithmetic

The ARM64 dynamic symbols identify the fixed-point rounding, multiplication, and division routines by name. Their offsets are pinned in the catalog. The matching ranges come from the ARM64 analysis image.

The upstream source context is `src/base/ftcalc.c` in the older FreeType tree. Compare the behavior to the public function definitions. This is evidence for the routine family and its signed 16.16 behavior. The exact vendor revision and flags used to build these ranges are unknown. [Upstream FreeType source](https://github.com/freetype/freetype/blob/VER-2-4-12/src/base/ftcalc.c)

Include `<hcr2/freetype-fixed.hpp>` for the shared `FT_Long` and `FT_Fixed` types and declarations. The AArch64 routines take signed integer arguments in `x0`, `x1`, and `x2` as applicable and return the result in `x0`.
