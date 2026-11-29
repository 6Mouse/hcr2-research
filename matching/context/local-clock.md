# Local clock

The 20-byte HCR2 1.76.1 ARM64 routine at `0x1cbe1e8` passes a null pointer and tail-calls the platform's `time` import. HCR2 1.7.0 exports the corresponding ARMv7 routine as `Utils::getLocalTimeStampNow()`. The matching source keeps the platform call as a dependency.

Use `<hcr2/local-clock.hpp>` for the declaration. The task retains the reference's frame pointer even though the tail call does not need to keep the frame live.
