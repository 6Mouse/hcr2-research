# Function matching

## Set up the tools

Use the [pinned Android NDK and local setup commands](TOOLCHAIN.md). Run `python -m tools.match_core smoke-test` from the checkout before debugging a candidate. Pass `--ndk` if the verifier needs an explicit SDK path. The smoke test compiles synthetic examples and exercises both a match and an expected rejection.

## Choose and claim an open task

1. Browse [Ready to match](https://6mouse.github.io/hcr2-research/catalog/?state=enrolled), or run `python -m tools.match_core list` in the checkout. The workflow below uses `ARM64-011` as an example submission. Substitute an **Open** task and take its path and PR title from its brief.
2. Use **Claim** on the catalog row and save the issue URL. Claims are public and non-exclusive. For a **Needs review** range, give the maintainer the reference fingerprint, function bounds, evidence of game authorship, and proposed dependencies. Wait for a task ID and published brief before opening a PR.
3. Use your fork for the contribution branch. In the example commands, replace `YOUR-LOGIN` with your GitHub login. Run the clone and remote setup once. In an existing clone, inspect `git remote -v` and use the remote names that point to the fork and the project.

```text
gh auth status
git clone https://github.com/YOUR-LOGIN/hcr2-research.git
cd hcr2-research
git remote add upstream https://github.com/6Mouse/hcr2-research.git
git fetch upstream main
git switch -c match/arm64-011 upstream/main
python -m tools.match_core task ARM64-011
```

If you need to sign in, use `gh auth login --web`. If HTTPS Git needs to use that login for pushes, run `gh auth setup-git`. If you need a fork, [create it on GitHub](https://github.com/6Mouse/hcr2-research/fork) before cloning. Keep each additional task on its own branch or worktree based on current upstream `main`.

## Work from the brief or inspect a permitted reference

The public brief specifies the signature, behavior, shared declarations, dependencies, and expected size and SHA-256. You can write C++ from that evidence and check the hash without a reference file. For direct byte inspection, use a lawfully accessible copy of the exact reference named in the brief. The stock APKS pinned in `baseline.json` is the input for **archive** tasks. The image pinned in `core_matches.json` is the input for **analysis** tasks. Keep reference files, disassembler databases, and raw bytes local.

`ARM64-010` is a completed example for a small accessor. Use the same steps on your open task. [Accepted external-fork PR](https://github.com/6Mouse/hcr2-research/pull/24)

1. Read the brief and [terrain geometry context](matching/context/terrain-block-geometry.md). Record the range start, its 20-byte length, and the declared float return type. The [stock range index](https://6mouse.github.io/hcr2-research/arm64-unwind-ranges.tsv) gives the virtual address and file offset in separate columns. For this task they are both `0x12917a8`.
2. With the permitted ELF available, use `llvm-readelf -h -l` from the pinned NDK to check the AArch64 type and executable segment mapping. Open the ELF with an AArch64 disassembler such as Ghidra and navigate to the virtual address in the listing. If the disassembler rebased the image, apply that mapping first. Use the file offset for the byte span and the virtual address for the listing. Inspect only the enrolled function.
3. Check what the function reads and returns. Under the listed ABI, the object pointer arrives in `x0` and a scalar float result is in `s0`. A load from an object member into `s0` is evidence for a float accessor. Match its displacement to the shared layout and use the corresponding C++ member expression. Keep the task's signature, linkage, and approved dependencies. The verifier applies the frame-pointer and scheduling settings from the catalog.
4. Read `matching/candidates/ARM64-010.cpp` for the accepted implementation. For your own task, use the listed candidate path, shared header, and one catalog-named or offset-named definition. Follow the [quality standards](https://6mouse.github.io/hcr2-research/standards/) and run the local check before staging the file.

```text
python -m tools.match_core check ARM64-010 --candidate matching/candidates/ARM64-010.cpp
```

## Diagnose a failing check

- **NDK or compiler error.** Check the `--ndk` folder, compiler version, includes, and exact function name. Run the smoke test before interpreting a candidate mismatch.
- **ELF or relocation error.** Check linkage, signature, approved dependency names, and whether you added an unexpected external reference. If the brief needs a new relocation or different compiler setting, record the evidence on the claim for maintainer review.
- **Byte mismatch.** Check the reported size and SHA-256. If the brief leaves a behavior or layout detail uncertain, ask on the claim. With the permitted image, add `--analysis-image` for an analysis task or `--archive` for an archive task to see the first differing offset relative to the function.

Use an unused `--diagnostics-dir` under the ignored `local-output` directory to keep the compiled object for local inspection. Create `local-output` first if it does not exist. Use `llvm-objdump` from the same NDK to inspect instructions and relocations. Run it by its full path if the NDK's `bin` folder is outside your `PATH`. The saved object shows the compiler's output before the verifier applies approved relocations.

```text
python -m tools.match_core check ARM64-010 --candidate matching/candidates/ARM64-010.cpp --analysis-image private-inputs/permitted-analysis.elf --diagnostics-dir local-output/arm64-010-check
llvm-objdump -dr local-output/arm64-010-check/candidate.o
```

Without the image, omit `--analysis-image` to run a size and hash check. Keep the diagnostic directory local.

## Commit and submit

Run `git fetch upstream main` and recheck the matching entry in `git show upstream/main:core_matches.json` before posting. If somebody already merged an exact match, choose another open task. Stage the exact candidate path and confirm it is the only staged file. If Git asks for an author, set your own `user.name` and `user.email` with `git config --local` in this checkout. Replace `CLAIM-NUMBER` and `YOUR-LOGIN` below with the actual values.

```text
python -m tools.match_core check ARM64-011 --candidate matching/candidates/ARM64-011.cpp
git add -- matching/candidates/ARM64-011.cpp
git diff --cached --name-only
git commit -m "[ARM64-011] Match terrainBlockStartPos"
git push -u origin match/arm64-011
gh pr create --repo 6Mouse/hcr2-research --base main --head YOUR-LOGIN:match/arm64-011 --title "[ARM64-011] Match terrainBlockStartPos" --body "Closes #CLAIM-NUMBER. The local size and SHA-256 check passed."
```

Run `gh pr checks PR-NUMBER --repo 6Mouse/hcr2-research --watch` using the number GitHub returned. Inspect **Central submission check** on the PR. If a candidate fails, fix the same file and push another commit to the same branch. If the workflow is awaiting first-time contributor approval, the maintainer needs to approve the run. [GitHub fork approval](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/approve-runs-from-forks)

The repository owner reviews and squash-merges a passing match into `main`. The project reruns verification and publishes the updated progress after the merge. See [maintainer instructions](MAINTAINING.md) for enrollment and release checks.
