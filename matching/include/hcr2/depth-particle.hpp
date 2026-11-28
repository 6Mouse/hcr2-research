#pragma once

#include <stddef.h>

// Partial layout inferred from accesses through the primary virtual table.
// The purpose of the byte and the remaining class layout are unknown.
struct DepthParticleStatePrefix {
    unsigned char unknown_prefix[0x2F9];
    unsigned char secondary_byte;
    unsigned char unknown_between_fields[0x708 - 0x2FA];
    unsigned char stored_byte;
};

static_assert(offsetof(DepthParticleStatePrefix, secondary_byte) == 0x2F9);
static_assert(offsetof(DepthParticleStatePrefix, stored_byte) == 0x708);

extern "C" void DepthParticleSystemSetByte(DepthParticleStatePrefix* state, unsigned char value);
extern "C" unsigned char DepthParticleSystemGetByte(const DepthParticleStatePrefix* state);
extern "C" void DepthParticleSystemSetSecondaryByte(DepthParticleStatePrefix* state, unsigned char value);
