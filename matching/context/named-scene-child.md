# Named scene child lookup

The 56-byte utility at `0x1cbcc3c` is called by HCR2's custom-level popup when it resolves named UI widgets. It checks the root pointer and the length of an Android libc++ string, then forwards the same arguments to the child lookup at `0x1efd168`. The neighboring utility code and the historical `Utils::findChildByName` symbol help identify its role. The wrapper name and opaque node type in the header are inferred.

Use `<hcr2/named-scene-child.hpp>` for both declarations. The `name` argument refers to a valid string. A null root or an empty name returns null without calling the lookup. For a valid root and a nonempty name, return exactly what the dependency returns. The central verifier resolves the single tail-call relocation.
