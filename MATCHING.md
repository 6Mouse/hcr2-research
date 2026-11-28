# Match a core function

This track covers selected math and utility routines from the pinned HCR2 **1.76.1 arm64-v8a** core. The source tree holds one C++ candidate per enrolled function. Reference images and bytes stay local.

## Claim a function

Anyone signed in to GitHub can claim a function by its stock file offset or an enrolled task ID. The dashboard links to the form and shows how to find existing claims. You can enter an offset outside the unwind index. Claims are public and non-exclusive. [Search the index](https://6mouse.github.io/hcr2-research/#range-index) · [Open a claim](https://github.com/6Mouse/hcr2-research/issues/new?template=function-claim.yml)

If the claimed routine has no task ID, use the reference form to provide its identity, exact bounds, and provenance. The maintainer checks that evidence, records the byte digest, and opens the matching task. A claim provides a place to coordinate before this review. [Propose a reference](https://github.com/6Mouse/hcr2-research/issues/new?template=reference.yml)

## Contribute

1. Pick any open function and read its brief, shared header, and source and symbol evidence. Check its open PRs to see who is already working on it. A draft PR can signal work in progress. The same briefs are available in a clone with `python -m tools.match_core task ARM64-001`, substituting your task ID. [Dashboard](https://6mouse.github.io/hcr2-research/#matching)
2. Write the candidate at the path in the brief. Include its `hcr2/*.hpp` header and use the declared C-linkage signature. Both GitHub and the local checker resolve headers from `matching/include`. Use the named dependencies in the brief, write readable C++, and label uncertain names or behavior with an `Inferred` comment. Inline assembly, embedded byte sequences, and compiler tricks used solely to force a match are outside the review standard.
3. Submit only the candidate file in a PR named `[ARM64-001] Match FT_FloorFix`, substituting your task ID and symbol. Describe the behavior and the evidence behind any inferred names.
4. Open **Central submission check** on the PR. GitHub compiles your file with the base branch's verifier and Android NDK **27.3.13750724 (r27d)**. The run summary reports expected and compiled size and SHA-256. Push changes to rerun it. Mark the PR ready for review after it passes. GitHub may require approval to run a first-time fork contribution. A passing check puts the candidate up for review. The maintainer's merge and a recheck on `main` are what update public progress.

Local compilation is optional. If you install the pinned NDK, run `python -m tools.match_core check ARM64-001` with your ID. Use `--ndk` for a custom SDK path, `--archive` for a direct comparison on an archive task, or `--analysis-image` for a direct comparison on an analysis task. `python -m tools.match_core smoke-test` exercises the central compiler path with an exact synthetic match and a mismatch that both use a shared header.

## Task context

Each task brief links to its shared declarations and the evidence for the symbol, source file, and layout. The FreeType groups have named ARM64 symbols and public upstream source context. The HCR2 groups cite historical symbols or runtime type information. The current game source filenames remain unknown. [Shared headers](matching/include/hcr2) · [Context and provenance](matching/context)

The analysis image has a different SHA-256 than the packaged library, and these bytes differ from the archive's bytes. The dashboard and Discord track analysis-reference results separately. The [task catalog](core_matches.json) pins each digest, so contributors can check candidates without receiving the image.

GitHub compiles one submitted function with the shared headers and compares its final code to the size and digest in the base commit. For tasks with reviewed AArch64 relocations, the verifier first checks the exact offsets, types, symbol names, and addends. It then resolves those sites at the recorded virtual addresses and hashes every byte, including the resolved instructions. `ARM64-013` is the first task to use this path. Its reference branch targets the linkage stub for `FT_Vector_Rotate`. [Arm relocation definitions](https://github.com/ARM-software/abi-aa/blob/main/aaelf64/aaelf64.rst)

The supported kinds cover direct calls and jumps, `ADR` and `ADRP`, and low-address fields in immediate adds or 64-bit loads and stores, including 64-bit GOT loads. The verifier treats additional or changed fixups as an error. The catalog pins the original VMA separately from the file offset. PLT and GOT sites use the actual slot address from the reference. Linker transformations such as relaxation and branch stubs beyond the recorded target require further support.

## Enroll and record

The maintainer reviews the role and exact file boundaries for a selected routine. `--offset` is a **file offset in `libcocos2dcpp.so`**. For the example command, replace the offset, byte count, note, and archive path with verified information. Leave a candidate out of the catalog when its boundaries or provenance are uncertain.

```powershell
python -m tools.match_core enroll ARM64-004 example_name --offset 0x1000 --size 16 --note "Explain the verified function boundary and role" --archive "C:\path\to\HCR2-1.76.1.apks"
```

Review and commit `core_matches.json` to open that task. The command pins the raw archive range to its hash. The [toolchain file](toolchain.json) defines the compiler used for this pilot. The original 1.76.1 build flags remain unverified.

Use the stock unwind index to locate a range for a proposal. Confirm boundaries and provenance independently before enrollment. The index measures discovery coverage. Match totals come from accepted catalog entries. [Range index](https://6mouse.github.io/hcr2-research/#range-index) · [Method and IDA counts](FUNCTION_COUNTS.md)

Review the C++ and squash-merge a passing candidate PR. On `main`, CI recompiles it and checks its size and the digest pinned at enrollment. It then confirms who merged the PR and that the reviewed source matches the one on `main`. A passing owner merge is recorded automatically. Pages publishes the enrolled and verified bytes in decimal MB, and the configured Discord webhook gets an update. Overlapping reference ranges are rejected. The whole-core machine-code total remains unmeasured.

If a passing merge needs manual recovery, run the following command with that PR's ID and URL to compare its local reference bytes and record it. Commit the catalog change to `main`.

```powershell
python -m tools.match_core record ARM64-001 --analysis-image "C:\path\to\libcocos2dcpp-arm64-analysis.so" --evidence "https://github.com/6Mouse/hcr2-research/pull/123"
```

For an archive task, use `--archive "C:\path\to\HCR2-1.76.1.apks"` in place of `--analysis-image`.
