"""Build a browsable catalog from stock ARM64 unwind metadata."""
from hashlib import sha256
import re

from core_matches import offset_symbol
from tools.index_unwind import TSV_HEADER


ORIGINS_FILE = 'discovery_origins.json'
ROW = re.compile(rb'(0x[0-9a-f]+)\t(0x[0-9a-f]+)\t([1-9][0-9]*)')
MAX_SAFE_INTEGER = (1 << 53) - 1  # The JSON is also used directly by a browser.


def build_discovery_catalog(ranges, index, matches, origins):
    """Describe stock ranges and overlay exact reviewed or excluded ranges."""
    if not ranges.startswith(TSV_HEADER) or sha256(ranges).hexdigest() != index['ranges_sha256']:
        raise ValueError('The discovery catalog requires the pinned unwind table.')
    if origins['engine_sha256'] != index['engine_sha256']:
        raise ValueError('The known origins refer to a different stock library.')

    reviewed = {(entry['file_offset'], entry['bytes']): entry for entry in matches}
    excluded = {}
    for entry in origins['excluded']:
        offset, size = entry['file_offset'], entry['bytes']
        key = (offset, size)
        overlaps_match = any(offset < start + length and start < offset + size for start, length in reviewed)
        if key in excluded or overlaps_match or not entry['reason'].strip():
            raise ValueError('Discovery exclusions must be distinct, explained, and outside the matching catalog.')
        excluded[key] = entry['reason']

    rows = []
    counts = dict.fromkeys(('unreviewed', 'enrolled', 'verified', 'excluded'), 0)
    offsets = set()
    indexed_exclusions = set()
    previous_address = -1
    for number, line in enumerate(ranges[len(TSV_HEADER):].splitlines(), start=2):
        row = ROW.fullmatch(line)
        if row is None:
            raise ValueError(f'Invalid unwind table row at line {number}.')
        address = int(row[1], 16)
        offset = int(row[2], 16)
        size = int(row[3])
        if (address <= previous_address or offset in offsets or address % 4 or offset % 4 or size % 4 or
                max(address, offset) + size > MAX_SAFE_INTEGER):
            raise ValueError(f'Unordered, repeated, or invalid unwind range at line {number}.')
        previous_address = address
        offsets.add(offset)
        record = dict(name=offset_symbol(offset), virtual_address=address, file_offset=offset, bytes=size,
                      state='unreviewed')
        key = (offset, size)
        if key in reviewed:
            task = reviewed[key]
            record.update(state='verified' if task.get('verified_on') else 'enrolled', task_id=task['id'])
        elif key in excluded:
            record.update(state='excluded', reason=excluded[key])
            indexed_exclusions.add(key)
        counts[record['state']] += 1
        rows.append(record)
    if len(rows) != index['unique_ranges'] or len(rows) != index['unique_starts']:
        raise ValueError('The discovery catalog row count differs from the unwind manifest.')
    if len(indexed_exclusions) != len(excluded):
        raise ValueError('A known exclusion is missing from the unwind index at its recorded start and size.')

    return dict(schema=1, kind='stock-unwind-discovery', version=index['version'], abi=index['abi'],
                library=index['library'], engine_sha256=index['engine_sha256'],
                note=('Rows describe stock unwind ranges. Ownership and exact function boundaries require review '
                      'before enrollment. Only independently reviewed tasks contribute to matching progress.'),
                counts=counts, entries=rows)
