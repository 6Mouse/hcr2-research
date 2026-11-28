# FreeType angles and polar coordinates

The ARM64 dynamic symbol table names both `FT_Angle_Diff` and `FT_Vector_From_Polar`. The pinned ARM64 references are the bodies in the local analysis image. Both have upstream source context in `src/base/fttrigon.c`. The FreeType 2.6 source contains the null-pointer guard observed in the polar conversion. The exact source revision and original compiler flags are unverified. [FreeType 2.6 source](https://github.com/freetype/freetype/blob/VER-2-6/src/base/fttrigon.c)

Include `<hcr2/freetype-angle.hpp>`. The angle difference computes `to - from` in signed 16.16 degrees and wraps it into the interval greater than −180° and at most 180°.

The polar conversion accepts a pointer to two signed LP64 components, a length, and an angle. It returns immediately for a null pointer. Otherwise it sets the vector to the supplied length on the X axis, then passes the vector and angle to `FT_Vector_Rotate`. The ARM64 branch goes through the `FT_Vector_Rotate` entry in the Procedure Linkage Table. The verifier resolves that branch against the reviewed reference address.
