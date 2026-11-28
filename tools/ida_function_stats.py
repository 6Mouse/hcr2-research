"""Report aggregate function coverage from an IDA analysis database."""
import json
from pathlib import Path


def merge_ranges(ranges):
    merged = []
    for start, end in sorted(ranges):
        if start >= end:
            continue
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def analyze():
    import ida_auto
    import ida_bytes
    import ida_nalt
    import idautils

    if not ida_auto.auto_wait():
        raise RuntimeError('IDA autoanalysis was interrupted.')
    functions = set(idautils.Functions())
    chunks = [chunk for entry in functions for chunk in idautils.Chunks(entry)]
    ranges = merge_ranges(chunks)
    instruction_bytes = sum(min(ida_bytes.get_item_size(address), end - address)
                            for start, end in ranges for address in idautils.Heads(start, end)
                            if ida_bytes.is_code(ida_bytes.get_full_flags(address)))
    return dict(input_sha256=ida_nalt.retrieve_input_file_sha256().hex(),
                functions_recognized=len(functions),
                sum_of_function_chunk_bytes=sum(end - start for start, end in chunks),
                unique_function_range_bytes=sum(end - start for start, end in ranges),
                instruction_item_bytes=instruction_bytes)


if __name__ == '__main__':
    import idc

    report = json.dumps(analyze(), indent=2) + '\n'
    if len(idc.ARGV) == 2:
        Path(idc.ARGV[1]).write_text(report, encoding='utf-8')
        idc.qexit(0)
    else:
        print(report)
