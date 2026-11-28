# Match a core function

This track covers selected, self-contained math and utility routines from the pinned HCR2 **1.76.1 arm64-v8a** core. The source tree holds one C++ candidate per enrolled function. Reference images and bytes stay local.

## Contribute

1. Pick any open function from the [dashboard](https://6mouse.github.io/hcr2-research/#matching) and open its task brief. In a local clone, run `python -m tools.match_core list` to see the catalog and `python -m tools.match_core task ARM64-001` to read a brief. If there are no open functions, [propose a reference](https://github.com/6Mouse/hcr2-research/issues/new?template=reference.yml) or choose an open research task.
2. Install Android NDK **27.3.13750724 (r27d)**. Run `python -m tools.verify_fixture --function HCR2-005` for a compiler smoke test with a synthetic fixture. Write the candidate at the path in the brief and use its C-linkage signature when provided. Use readable C++ and explain uncertain names or behavior with an `Inferred` comment. Keep the routine self-contained. Inline assembly, embedded byte sequences, and compiler tricks used solely to force a match are outside the review standard.
3. Run `python -m tools.match_core check ARM64-001` with your ID. The checker uses the catalog digest. For a direct comparison, use `--archive` for an archive task or `--analysis-image` for an analysis task. If the NDK is outside the default SDK location, add `--ndk` with its path.
4. Submit just the candidate source in a PR named `[ARM64-001] Match FT_FloorFix`, substituting your task ID and symbol. Paste the check command and result in the description. CI recompiles and checks the code section's length and SHA-256 against the reviewed catalog entry.

## First tasks

`ARM64-001` through `ARM64-003` are FreeType fixed-point math routines linked into the core library. Stock loader metadata establishes their symbol names and byte ranges. The pinned, non-loadable local analysis image supplies their readable bodies. The bodies follow the signed rounding behavior documented in the [older FreeType implementation](https://raw.githubusercontent.com/freetype/freetype/VER-2-4-12/src/base/ftcalc.c). The compiler flags that produced the linked routines are unverified.

The analysis image has a different SHA-256 than the packaged library, and these bytes differ from the archive's bytes. The dashboard and Discord track analysis-reference results separately. The [task catalog](core_matches.json) pins each digest, so contributors can check candidates without receiving the image.

`ARM64-004` and `ARM64-005` are HCR2 routines in the same library. The first is a ramped-weight helper compared against the named `Utils::getRampedWeight` function in 1.7.0. The second writes a byte in the game's depth particle renderer and was identified through the `DepthParticleSystem` virtual table in both 1.76.1 binaries. Both names are inferred for the ARM64 candidates. The verifier uses the same pinned compiler and keeps leaf frame pointers for these tasks, as observed in both ARM64 reference bodies.

## Enroll and record

The maintainer reviews the role and exact file boundaries for a selected routine. `--offset` is a **file offset in `libcocos2dcpp.so`**. For the example command, replace the offset, byte count, note, and archive path with verified information. Leave a candidate out of the catalog when its boundaries or provenance are uncertain.

```powershell
python -m tools.match_core enroll ARM64-004 example_name --offset 0x1000 --size 16 --note "Explain the verified function boundary and role" --archive "C:\path\to\HCR2-1.76.1.apks"
```

Review and commit `core_matches.json` to open that task. The command pins the raw archive range to its hash. The [toolchain file](toolchain.json) defines the compiler used for this pilot. The original 1.76.1 build flags remain unverified.

For an aggregate count from a local IDA analysis, see [Counting recognized functions](FUNCTION_COUNTS.md).

Review the C++ and squash-merge a passing candidate PR. On `main`, CI recompiles it and checks its size and the digest pinned at enrollment. It then confirms who merged the PR and that the reviewed source matches the one on `main`. A passing owner merge is recorded automatically. Pages publishes the enrolled and verified bytes in decimal MB, and the configured Discord webhook gets an update. Overlapping reference ranges are rejected. The whole-core machine-code total remains unmeasured.

If a passing merge needs manual recovery, run the following command with that PR's ID and URL to compare its local reference bytes and record it. Commit the catalog change to `main`.

```powershell
python -m tools.match_core record ARM64-001 --analysis-image "C:\path\to\libcocos2dcpp-arm64-analysis.so" --evidence "https://github.com/6Mouse/hcr2-research/pull/123"
```

For an archive task, use `--archive "C:\path\to\HCR2-1.76.1.apks"` in place of `--analysis-image`.
