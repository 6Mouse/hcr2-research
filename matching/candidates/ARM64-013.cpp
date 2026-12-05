#include <hcr2/named-scene-child.hpp>

extern `C` SceneNode* findNonemptyNamedChild(SceneNode* root, const std::string& name) {
    if (root == nullptr || name.empty()) {
        return nullptr;
    }
    return lookupNamedChild(root, name);
}

