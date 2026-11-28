# FreeType angle difference

The ARM64 dynamic symbol table names this routine `FT_Angle_Diff`. The pinned ARM64 reference is the body in the local analysis image. The matching source context is the public FreeType file `src/base/fttrigon.c`. The exact source revision and original compiler flags are unverified. [Upstream FreeType source](https://github.com/freetype/freetype/blob/VER-2-4-12/src/base/fttrigon.c)

Include `<hcr2/freetype-angle.hpp>`. The inputs and result are signed 16.16 degrees. The routine computes `to - from` and wraps it into the interval greater than −180° and at most 180°.
