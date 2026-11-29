#pragma once

#include <string>

struct SceneNode;

extern "C" SceneNode* lookupNamedChild(SceneNode* root, const std::string& name);
extern "C" SceneNode* findNonemptyNamedChild(SceneNode* root, const std::string& name);
