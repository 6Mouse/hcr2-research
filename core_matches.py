"""Metadata for isolated function matches against the pinned ARM64 core."""
from datetime import date
import json
from pathlib import Path
import re
from urllib.parse import urlparse

from tools.aarch64_relocations import validate_sites

CATALOG = 'core_matches.json'
GAME_SCOPE = 'game-authored-functions'
PROJECT_URL = 'https://github.com/6Mouse/hcr2-research'


def candidate_path(identifier):
    return Path('matching') / 'candidates' / f'{identifier}.cpp'


def offset_symbol(file_offset):
    return f'sub_{file_offset:x}'


def context_paths(group):
    root = Path('matching')
    return root / 'include' / 'hcr2' / f'{group}.hpp', root / 'context' / f'{group}.md'


def format_task(entry):
    identifier, symbol = entry['id'], entry['symbol']
    alias = offset_symbol(entry['file_offset'])
    definition_names = symbol if symbol == alias else f'{symbol} or {alias}'
    kind = entry.get('reference_kind', 'archive')
    state = f'Verified on {entry["verified_on"]}' if entry.get('verified_on') else 'Open'
    lines = [f'{identifier} {symbol}', f'Status: {state}',
             f'Project: {PROJECT_URL}', '', entry['note']]
    if entry.get('ownership_evidence'):
        lines.extend(['', f'Game provenance: {entry["ownership_evidence"]}'])
    if entry.get('signature'):
        lines.extend(['', f'C++ signature: {entry["signature"]}'])
    if entry.get('context'):
        header, context = context_paths(entry['context'])
        lines.extend(['', f'Shared header: #include <hcr2/{header.name}>',
                      f'{PROJECT_URL}/blob/main/{header.as_posix()}',
                      f'Source and symbol evidence: {PROJECT_URL}/blob/main/{context.as_posix()}'])
    if entry.get('examples'):
        lines.extend(['', 'Examples:', *entry['examples']])
    lines.extend([
        '', f'Reference: {kind}', f'Reference file offset: 0x{entry["file_offset"]:x}',
        f'Function size: {entry["bytes"]} bytes', f'Function SHA-256: {entry["sha256"]}',
        '', f'Candidate: {candidate_path(identifier).as_posix()}',
        f'Allowed C++ definition names: {definition_names}',
        f'Pull request title: [{identifier}] Match {symbol}',
        'Workflow: https://6mouse.github.io/hcr2-research/agent.txt',
    ])
    lines.append('GitHub checks the compiled size and SHA-256 without a reference upload.')
    if kind == 'analysis':
        lines.append('Direct local comparison requires a permitted copy of the analysis image pinned in core_matches.json.')
        lines.append('This task counts toward analysis-reference totals only.')
    else:
        lines.append('Direct local comparison requires a permitted copy of the stock archive pinned in baseline.json.')
    if entry.get('retain_leaf_frame_pointer'):
        lines.append('The verifier keeps frame pointers in leaf functions for this task.')
    if entry.get('disable_post_ra_scheduler'):
        lines.append('The verifier disables scheduling after register allocation for this task.')
    if entry.get('relocations'):
        lines.append('The verifier resolves the approved ARM64 relocations before comparing the bytes.')
        for site in entry['relocations']:
            lines.append(f'  +0x{site["offset"]:x} {site["kind"]} {site["symbol"]}')
    return '\n'.join(lines) + '\n'


def read_matches(data, baseline, root=None, *, allow_legacy=False):
    catalog = json.loads(data)
    game_scope = catalog.get('scope') == GAME_SCOPE
    if not game_scope and not (allow_legacy and 'scope' not in catalog):
        raise ValueError('The matching catalog must be scoped to game-authored functions.')
    if (catalog['version'], catalog['abi'], catalog['core_sha256']) != (
            baseline['version'], baseline['abi'], baseline['engine_sha256']):
        raise ValueError('The matching catalog must use the pinned ARM64 core build.')
    entries = catalog['functions']
    if not isinstance(entries, list):
        raise ValueError('Functions must be an array.')
    ids, symbols, spans = set(), set(), []
    for entry in entries:
        identifier, symbol = entry['id'], entry['symbol']
        if not re.fullmatch(r'ARM64-\d{3,}', identifier) or identifier in ids:
            raise ValueError(f'Invalid or repeated ID: {identifier}')
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,99}', symbol) or symbol in symbols:
            raise ValueError(f'{identifier}: invalid or repeated candidate symbol.')
        ids.add(identifier)
        symbols.add(symbol)
        kind = entry.get('reference_kind', 'archive')
        if kind not in {'archive', 'analysis'} or (kind == 'analysis' and
                not re.fullmatch(r'[0-9a-f]{64}', catalog.get('analysis_image_sha256', ''))):
            raise ValueError(f'{identifier}: expected an archive range or a pinned analysis image.')
        offset, size = entry['file_offset'], entry['bytes']
        if (type(offset) is not int or offset < 0 or offset % 4 or
                type(size) is not int or size <= 0 or size % 4):
            raise ValueError(f'{identifier}: invalid ARM64 file offset or byte length.')
        spans.append((offset, offset + size))
        if not re.fullmatch(r'[0-9a-f]{64}', entry['sha256']) or not entry['note'].strip():
            raise ValueError(f'{identifier}: missing digest or reference note.')
        evidence = entry.get('ownership_evidence')
        if game_scope and (not isinstance(evidence, str) or not evidence.strip()):
            raise ValueError(f'{identifier}: game ownership evidence is required.')
        if 'signature' in entry and (
                not isinstance(entry['signature'], str) or not entry['signature'].strip()):
            raise ValueError(f'{identifier}: expected a C++ signature.')
        if 'context' in entry:
            group = entry['context']
            if not isinstance(group, str) or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', group):
                raise ValueError(f'{identifier}: invalid shared context name.')
            if root is not None and not all((root / path).is_file() for path in context_paths(group)):
                raise ValueError(f'{identifier}: shared header or evidence page is missing.')
        if type(entry.get('retain_leaf_frame_pointer', False)) is not bool:
            raise ValueError(f'{identifier}: expected a boolean leaf frame pointer setting.')
        if type(entry.get('disable_post_ra_scheduler', False)) is not bool:
            raise ValueError(f'{identifier}: expected a boolean post-register-allocation scheduler setting.')
        validate_sites(entry)
        examples = entry.get('examples', [])
        if not isinstance(examples, list) or any(
                not isinstance(example, str) or not example.strip() for example in examples):
            raise ValueError(f'{identifier}: expected a list of examples.')
        if entry.get('verified_on'):
            stamp = entry['verified_on']
            evidence = urlparse(entry['evidence'])
            if date.fromisoformat(stamp).isoformat() != stamp or evidence.scheme != 'https' or not evidence.hostname:
                raise ValueError(f'{identifier}: expected a verification date and HTTPS review evidence.')
            if root is not None and not (root / candidate_path(identifier)).is_file():
                raise ValueError(f'{identifier}: accepted source is missing.')
    spans.sort()
    if any(right > next_left for (_, right), (next_left, _) in zip(spans, spans[1:])):
        raise ValueError('Reference ranges overlap. Each core byte may count once.')
    return catalog


def counts(entries):
    verified = [entry for entry in entries if entry.get('verified_on')]
    archive = [entry for entry in entries if entry.get('reference_kind', 'archive') == 'archive']
    verified_archive = [entry for entry in archive if entry.get('verified_on')]
    analysis = [entry for entry in entries if entry.get('reference_kind') == 'analysis']
    verified_analysis = [entry for entry in analysis if entry.get('verified_on')]
    return dict(enrolled_functions=len(entries), verified_functions=len(verified),
                enrolled_machine_code_bytes=sum(entry['bytes'] for entry in archive),
                verified_machine_code_bytes=sum(entry['bytes'] for entry in verified_archive),
                enrolled_analysis_bytes=sum(entry['bytes'] for entry in analysis),
                verified_analysis_bytes=sum(entry['bytes'] for entry in verified_analysis))
