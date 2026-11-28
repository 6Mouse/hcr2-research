# Counting recognized functions

## Search the stock unwind index

The index reads the pinned stock ARM64 core's `PT_GNU_EH_FRAME` table and uses its unwind records to locate file-backed executable ranges. The exported columns are virtual address, file offset, and size. The pinned stock index has 105,543 distinct ranges covering 20,788,636 unique file bytes. [Search the index](https://6mouse.github.io/hcr2-research/#range-index) · [Download the table](https://6mouse.github.io/hcr2-research/arm64-unwind-ranges.tsv) · [Manifest](data/arm64-unwind-index.json)

Use the index as a starting point for an individual reference proposal. An unwind record can cover a fragment, and functions can have no unwind entry. The covered bytes measure the union of the exported ranges. Verified matching totals come from the reviewed task catalog.

Regenerate and compare the published table and manifest with a local copy of the pinned archive.

```powershell
python -m tools.index_unwind "C:\path\to\HCR2-1.76.1.apks" --check
```

## IDA function coverage

IDA can report how many functions it recognized and how many bytes those ranges cover. The result depends on the input image, the analyzer version and the database. Use the stock 1.76.1 ARM64 core verified against `baseline.json` when comparing with this project.

## Get a report in IDA

Open a local copy of `lib/arm64-v8a/libcocos2dcpp.so` from the pinned ARM64 split in a fresh database. Run [tools/ida_function_stats.py](tools/ida_function_stats.py) using IDA's **File → Script file** command. It waits for autoanalysis and reports the input SHA-256 and aggregate counts. Keep the database and original library local.

| Field | Meaning |
| --- | --- |
| Recognized functions | Distinct entry points in that database. |
| Sum of function chunk bytes | Lengths of all chunks IDA assigned to functions. A shared tail can appear more than once. |
| Unique function range bytes | Union of the chunks. Each byte counts once, including any data inside those ranges. |
| Instruction item bytes | Bytes IDA marked as instructions within the unique function ranges. |

## Stock 1.76.1 ARM64 result

A fresh IDA Pro 9.2 analysis of the unchanged core returned the following counts. The input SHA-256 was `f2095931d9366d7e42e123fa127fc0523299280ad01066092204c855894c9be4`.

| Measurement | Result |
| --- | ---: |
| Recognized functions | 918 |
| Sum of function chunk bytes | 32,608 |
| Unique function range bytes | 32,584 |
| Instruction item bytes | 25,028 |

The stock [ELF report](release_inventory.json) records 105,543 unwind index entries. IDA's stock-file count describes the code it recognized in that file. It cannot establish the total number or byte sizes of all shipped functions.

## Analysis-image comparison

The same IDA Pro 9.2 procedure completed on the pinned local analysis image, SHA-256 `4958100bf28fab3531da9c21a691a0504210bcd959c4b074734ce075ad63ae96`.

| Measurement | Stock file | Analysis image |
| --- | ---: | ---: |
| Recognized functions | 918 | 101,593 |
| Sum of function chunk bytes | 32,608 | 18,351,488 |
| Unique function range bytes | 32,584 | 18,347,056 |
| Instruction item bytes | 25,028 | 18,339,444 |

The file-backed executable segment boundaries and unwind index contents are identical across the inputs. Within those segments, 20,586,737 bytes differ in the analysis image. Its IDA counts are coverage measurements for that image. The whole-core function total and the number of byte-matched functions are separate questions. The three enrolled FreeType references were checked against that image and differ from the corresponding stock ranges.

Each catalog entry needs independent evidence of the routine's identity, exact boundaries, and readable reference bytes before it can become a matching task.

[IDA function and chunk API](https://python.docs.hex-rays.com/idautils/index.html#idautils.Functions)
