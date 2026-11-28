"""Index stock ARM64 ELF unwind ranges without exporting code or symbols."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from struct import Struct
import sys
from zipfile import BadZipFile, ZipFile

from tools.ida_function_stats import merge_ranges


ROOT = Path(__file__).resolve().parents[1]
INDEX_DIR = Path('data')
RANGES_FILE = 'arm64-unwind-ranges.tsv'
MANIFEST_FILE = 'arm64-unwind-index.json'
PT_LOAD = 1
PF_X = 1
PT_GNU_EH_FRAME = 0x6474E550
ELF_HEADER = Struct('<HHIQQQIHHHHHH')
PROGRAM_HEADER = Struct('<IIQQQQQQ')
UNWIND_HEADER = Struct('<BBBBiI')
TABLE_ENTRY = Struct('<ii')
FRAME_RECORD = Struct('<II')
FRAME_RANGE = Struct('<ii')
TSV_HEADER = b'virtual_address_hex\tfile_offset_hex\tbyte_size\n'
NOTE = ('Discovery metadata from PT_GNU_EH_FRAME. Ranges can be fragments or overlap, and '
        'unwind coverage can omit functions. The totals describe unwind records.')


def load_headers(data):
    if not data.startswith(b'\x7fELF\x02\x01\x01') or len(data) < 16 + ELF_HEADER.size:
        raise ValueError('Expected a little-endian ELF64 file.')
    kind, machine, version, _, table, _, _, _, width, count, *_ = ELF_HEADER.unpack_from(data, 16)
    if (kind, machine, version, width) != (3, 183, 1, PROGRAM_HEADER.size):
        raise ValueError('Expected an ARM64 ELF64 shared library with standard program headers.')
    if count < 1 or table < 16 + ELF_HEADER.size or table + width * count > len(data):
        raise ValueError('Invalid ELF program header table.')
    loads, unwind = [], []
    for index in range(count):
        segment, flags, offset, address, _, size, memory_size, _ = PROGRAM_HEADER.unpack_from(
            data, table + index * width)
        if offset + size > len(data):
            raise ValueError('ELF program header extends beyond the file.')
        if segment == PT_LOAD:
            if size > memory_size:
                raise ValueError('Invalid file-backed load segment.')
            loads.append((address, offset, size, flags))
        elif segment == PT_GNU_EH_FRAME:
            unwind.append((address, offset, size))
    if len(unwind) != 1:
        raise ValueError('Expected exactly one PT_GNU_EH_FRAME segment.')
    return loads, unwind[0]


def file_offset(loads, address, size, *, executable=False):
    for start, offset, length, flags in loads:
        if start <= address and address + size <= start + length and (not executable or flags & PF_X):
            return offset + address - start
    raise ValueError('Unwind address is outside its required file-backed load segment.')


def frame_record(data, loads, address):
    offset = file_offset(loads, address, FRAME_RECORD.size)
    length, cie = FRAME_RECORD.unpack_from(data, offset)
    if not 4 <= length < 0xFFFFFFF0:
        raise ValueError('Unsupported .eh_frame record length.')
    file_offset(loads, address, length + 4)
    return offset, offset + length + 4, cie


def read_leb(data, offset, end):
    value = 0
    for shift in range(0, 70, 7):
        if offset >= end:
            break
        byte = data[offset]
        offset += 1
        value |= (byte & 127) << shift
        if not byte & 128:
            return value, offset
    raise ValueError('Invalid LEB128 field in .eh_frame.')


def require_supported_cie(data, loads, address):
    offset, end, cie = frame_record(data, loads, address)
    start = offset + FRAME_RECORD.size
    if cie != 0 or start >= end or data[start] != 1:
        raise ValueError('Unsupported CIE header.')
    terminator = data.find(b'\0', start + 1, end)
    if terminator < 0 or data[start + 1:terminator] not in (b'zR', b'zPLR'):
        raise ValueError('Unsupported CIE augmentation.')
    _, offset = read_leb(data, terminator + 1, end)  # Code alignment factor.
    _, offset = read_leb(data, offset, end)  # Data alignment factor, value unused.
    if offset >= end:
        raise ValueError('Missing CIE return-address register.')
    size, offset = read_leb(data, offset + 1, end)
    if not size or offset + size > end or data[offset + size - 1] != 0x1B:
        raise ValueError('Unsupported FDE pointer encoding. Expected pcrel sdata4.')


def unwind_ranges(data):
    loads, (hdr_address, hdr_offset, hdr_size) = load_headers(data)
    if hdr_size < UNWIND_HEADER.size or file_offset(loads, hdr_address, hdr_size) != hdr_offset:
        raise ValueError('Invalid PT_GNU_EH_FRAME segment.')
    version, pointer, count_encoding, table_encoding, delta, count = UNWIND_HEADER.unpack_from(data, hdr_offset)
    if (version, pointer, count_encoding, table_encoding) != (1, 0x1B, 0x03, 0x3B):
        raise ValueError('Unsupported PT_GNU_EH_FRAME encoding.')
    table_start = hdr_offset + UNWIND_HEADER.size
    table_end = table_start + TABLE_ENTRY.size * count
    if table_end > hdr_offset + hdr_size:
        raise ValueError('Unwind index exceeds PT_GNU_EH_FRAME.')
    frame_address = hdr_address + 4 + delta
    file_offset(loads, frame_address, FRAME_RECORD.size)
    rows, checked_cies = set(), set()
    last_start = -1
    for encoded_start, encoded_fde in TABLE_ENTRY.iter_unpack(memoryview(data)[table_start:table_end]):
        start, fde = hdr_address + encoded_start, hdr_address + encoded_fde
        if start < last_start or fde < frame_address:
            raise ValueError('Invalid unwind search table entry.')
        last_start = start
        offset, end, cie = frame_record(data, loads, fde)
        body = offset + FRAME_RECORD.size
        cie_address = fde + 4 - cie
        if not cie or cie_address < frame_address or cie_address >= fde or body + FRAME_RANGE.size > end:
            raise ValueError('Invalid FDE header.')
        if cie_address not in checked_cies:
            require_supported_cie(data, loads, cie_address)
            checked_cies.add(cie_address)
        start_delta, size = FRAME_RANGE.unpack_from(data, body)
        if fde + FRAME_RECORD.size + start_delta != start or start % 4 or size <= 0 or size % 4:
            raise ValueError('FDE disagrees with its aligned search-table range.')
        rows.add((start, file_offset(loads, start, size, executable=True), size))
    return count, sorted(rows)


def render_ranges(rows):
    lines = ''.join(f'{addr:#x}\t{offset:#x}\t{size}\n' for addr, offset, size in rows)
    return TSV_HEADER + lines.encode('ascii')


def index_archive(path, baseline):
    # The dashboard can load the public index without importing the local archive verifier.
    from project import verify_release

    verified = verify_release(path, baseline)
    if not (verified['match'] and verified['archive_match']):
        raise ValueError('The stock archive fingerprint differs from baseline.json.')
    with (ZipFile(path) as archive,
          ZipFile(BytesIO(archive.read(baseline['arm64_entry']))) as split):
        library = split.read(baseline['engine_entry'])
    if sha256(library).hexdigest() != baseline['engine_sha256']:
        raise ValueError('The library fingerprint differs from baseline.json.')
    count, rows = unwind_ranges(library)
    tsv = render_ranges(rows)
    extents = merge_ranges((offset, offset + size) for _, offset, size in rows)
    report = dict(schema=1, version=baseline['version'], abi=baseline['abi'],
                  archive_sha256=baseline['archive_sha256'], library=baseline['engine_entry'],
                  engine_sha256=baseline['engine_sha256'], table_entries=count, unique_ranges=len(rows),
                  unique_starts=len({address for address, _, _ in rows}),
                  covered_bytes=sum(end - start for start, end in extents),
                  ranges_sha256=sha256(tsv).hexdigest(), ranges_file=RANGES_FILE, note=NOTE)
    return report, tsv


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path, help='Local stock APKS pinned by baseline.json')
    parser.add_argument('--output-dir', type=Path, default=ROOT / INDEX_DIR)
    parser.add_argument('--check', action='store_true', help='Compare against existing index files')
    args = parser.parse_args()
    try:
        baseline = json.loads((ROOT / 'baseline.json').read_bytes())
        report, tsv = index_archive(args.archive, baseline)
        manifest = (json.dumps(report, indent=2) + '\n').encode('utf-8')
        for name, contents in ((RANGES_FILE, tsv), (MANIFEST_FILE, manifest)):
            target = args.output_dir / name
            if args.check:
                if target.read_bytes() != contents:
                    raise ValueError(f'The generated index differs from {target}.')
            else:
                args.output_dir.mkdir(parents=True, exist_ok=True)
                target.write_bytes(contents)
        print(f'{report["table_entries"]:,} unwind entries cover {report["covered_bytes"]:,} bytes.')
    except (OSError, BadZipFile, ValueError, KeyError) as exc:
        print(f'Unable to index release: {exc}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
