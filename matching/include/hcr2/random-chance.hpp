#pragma once

struct RandomState;

extern "C" unsigned long long nextRandomWord(RandomState* state);
extern "C" bool randomChance(RandomState* state, float probability);
