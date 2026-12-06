# Maintaining the matching queue

## Review a claim

1. Confirm the claim identifies the pinned HCR2 1.76.1 ARM64 image, an exact function range, and evidence that HCR2 owns the routine. The discovery index supplies candidate ranges. Cross-check the extent and ownership with an independently reviewed caller, class, or historical symbol. Leave engine, library, and uncertain origins out of the matching queue.
2. Record the observed ABI, shared declarations, example behavior, and any dependencies. A linked instruction needs a reviewed relocation kind, offset within the function, symbol, destination virtual address, and addend. Specify a per-task compiler setting only when supported by reference codegen. Keep reference files, bytes, and generated objects local.
3. Assign the next unused `ARM64-NNN` ID. Confirm any candidate required for verification uses ordinary C++ and the pinned tools. A reference hash alone establishes byte identity, while the review establishes that the routine belongs in the project.

## Enroll and publish the task

Run the following from the repository root with a permitted local reference. Replace each placeholder before running the command.

```text
python -m tools.match_core enroll <ID> <symbol> --offset <file-offset> --size <decimal-bytes> --note "<behavior and bounds evidence>" --ownership-evidence "<game authorship evidence>" --analysis-image "<local-analysis-ELF>"
```

Use `--archive "<pinned-stock.apks>"` in place of `--analysis-image` for a range whose reference bytes come from the stock archive. The verifier checks the artifact against the relevant top-level SHA-256 pin before recording the range digest. The file offset locates the bytes and the virtual address matters for relocation resolution. Preview both values in the catalog before accepting new metadata.

Complete the entry in `core_matches.json` with the reviewed `signature`, `context`, `examples`, and any applicable `virtual_address`, `relocations`, or compiler settings. Add the paired header at `matching/include/hcr2/<context>.hpp` and evidence page at `matching/context/<context>.md`. Keep enrollment separate from a contributor's one-file PR. The `enroll` command creates a reference entry. Review and complete the task brief before publishing it.

```text
python project.py check
python -m tools.match_core task <ID>
```

Check that the task says `Open`, identifies the correct reference kind, links its header and evidence, and has the expected size and signature. After the catalog change reaches `main`, confirm the task appears in the [ready-to-match queue](https://6mouse.github.io/hcr2-research/catalog/?state=enrolled) and add its ID to the claim.

## Review and merge a contribution

1. Review the current PR head, claim, and one-file diff. Confirm the path, title, function signature, C++ implementation, and scope match the brief. If an outside-fork run is waiting, inspect the diff before approving the run for that exact head. [Approving fork workflow runs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/approve-runs-from-forks)
2. Confirm **Central submission check** passed for that head. Use the repository owner's account to squash merge into `main`. With GitHub CLI, substitute the reviewed PR number and commit SHA in `gh pr merge <PR> --repo 6Mouse/hcr2-research --squash --match-head-commit <SHA>`.
3. Wait for the `ARM64 core research` push workflow. It rechecks the compiled function, records the verification and PR link, and publishes the dashboard. Verify the task shows `Verified` and the appropriate byte total grew. If another PR already landed the task, preserve its verification and close the duplicate with a link to the accepted contribution. [Progress dashboard](https://6mouse.github.io/hcr2-research/#matching)
