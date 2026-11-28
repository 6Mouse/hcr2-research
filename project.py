"""Local baseline verification, exact comparison, and dashboard generation."""
import argparse
from collections import Counter
import hashlib
from html import escape
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import SpooledTemporaryFile
from urllib.parse import urlencode, urlparse
from zipfile import BadZipFile, ZipFile

from core_matches import (CATALOG, PROJECT_URL, candidate_path, context_paths, counts as match_counts,
                          format_task, read_matches)
from tools.index_unwind import INDEX_DIR, MANIFEST_FILE, RANGES_FILE, TSV_HEADER

ROOT = Path(__file__).resolve().parent
BLOCK = 1024 * 1024
INVENTORY = 'release_inventory.json'


def digest(stream):
    result = hashlib.sha256()
    for block in iter(lambda: stream.read(BLOCK), b''):
        result.update(block)
    return result.hexdigest()


def compare(reference, candidate):
    first_difference = None
    offset = 0
    left_hash, right_hash = hashlib.sha256(), hashlib.sha256()
    left_size = right_size = 0
    with reference.open('rb') as left, candidate.open('rb') as right:
        while True:
            a, b = left.read(BLOCK), right.read(BLOCK)
            if not a and not b:
                break
            if first_difference is None and a != b:
                relative = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
                first_difference = offset + relative
            left_hash.update(a)
            right_hash.update(b)
            left_size += len(a)
            right_size += len(b)
            offset += BLOCK
    return dict(match=first_difference is None, first_difference=first_difference,
                reference_bytes=left_size, candidate_bytes=right_size,
                reference_sha256=left_hash.hexdigest(), candidate_sha256=right_hash.hexdigest())


def verify_release(path, baseline):
    with path.open('rb') as source:
        sha = digest(source)
    report = dict(match=False, archive_sha256=sha, archive_bytes=path.stat().st_size)
    with ZipFile(path) as archive:
        with archive.open(baseline['base_entry']) as base:
            report['base_sha256'] = digest(base)
        with archive.open(baseline['arm64_entry']) as split, SpooledTemporaryFile(max_size=BLOCK) as local:
            arm64_hash = hashlib.sha256()
            for block in iter(lambda: split.read(BLOCK), b''):
                arm64_hash.update(block)
                local.write(block)
            report['arm64_sha256'] = arm64_hash.hexdigest()
            with ZipFile(local) as apk, apk.open(baseline['engine_entry']) as engine:
                report['engine_sha256'] = digest(engine)
    report['archive_match'] = (sha == baseline['archive_sha256'] and
                               report['archive_bytes'] == baseline['archive_bytes'])
    report['match'] = all(report[key] == baseline[key] for key in
                          ('base_sha256', 'arm64_sha256', 'engine_sha256'))
    return report


def read_tasks(data):
    tasks = json.loads(data)
    if not isinstance(tasks, list):
        raise ValueError('The task catalog must be an array.')
    seen = set()
    for task in tasks:
        identifier = task['id']
        if not re.fullmatch(r'HCR2-\d{3,}', identifier) or identifier in seen:
            raise ValueError(f'Invalid or duplicate task ID: {identifier}')
        seen.add(identifier)
        if task['state'] not in {'open', 'claimed', 'in review', 'verified'}:
            raise ValueError(f'Invalid status for {identifier}')
        if not all(task[k].strip() for k in ('title', 'area', 'acceptance')):
            raise ValueError(f'Missing task description for {identifier}')
        evidence = task.get('evidence', '')
        if evidence:
            url = urlparse(evidence)
            if url.scheme != 'https' or not url.hostname:
                raise ValueError(f'{identifier} requires an HTTPS evidence URL')
        if task['state'] == 'verified':
            contributor = task.get('contributor', '').strip()
            reviewer = task.get('reviewer', '').strip()
            if not contributor or not reviewer or contributor.casefold() == reviewer.casefold() or not evidence:
                raise ValueError(f'{identifier} requires an independent reviewer and HTTPS evidence')
    return tasks


def core_progress(baseline, tasks, matches=()):
    counts = match_counts(matches)
    enrolled = Counter(entry.get('reference_kind', 'archive') for entry in matches)
    verified = Counter(entry.get('reference_kind', 'archive') for entry in matches
                       if entry.get('verified_on'))
    references = {
        kind: dict(enrolled_functions=enrolled[kind], verified_functions=verified[kind],
                   enrolled_bytes=counts[f'enrolled_{byte_key}'],
                   verified_bytes=counts[f'verified_{byte_key}'])
        for kind, byte_key in (('archive', 'machine_code_bytes'), ('analysis', 'analysis_bytes'))
    }
    return dict(scope='hcr2-1.76.1-arm64-core', version=baseline['version'], abi=baseline['abi'],
                library=baseline['engine_entry'], sha256=baseline['engine_sha256'],
                **counts, references=references,
                verified_machine_code_mb=counts['verified_machine_code_bytes'] / 1_000_000,
                enrolled_machine_code_mb=counts['enrolled_machine_code_bytes'] / 1_000_000,
                total_machine_code_bytes=None, total_machine_code_mb=None,
                verified_observations=sum(task['state'] == 'verified' for task in tasks),
                observation_tasks=len(tasks), release_inventory=INVENTORY)


def publish_range_index(baseline, output):
    directory = ROOT / INDEX_DIR
    manifest = (directory / MANIFEST_FILE).read_bytes()
    index = json.loads(manifest)
    if (index['schema'], index['version'], index['abi'], index['archive_sha256'],
            index['library'], index['engine_sha256'], index['ranges_file']) != (
            1, baseline['version'], baseline['abi'], baseline['archive_sha256'],
            baseline['engine_entry'], baseline['engine_sha256'], RANGES_FILE):
        raise ValueError('The discovery index must describe the pinned stock library.')
    ranges = (directory / RANGES_FILE).read_bytes()
    if (not ranges.startswith(TSV_HEADER) or ranges.count(b'\n') != index['unique_ranges'] + 1 or
            hashlib.sha256(ranges).hexdigest() != index['ranges_sha256']):
        raise ValueError('The discovery table differs from its manifest.')
    (output / MANIFEST_FILE).write_bytes(manifest)
    (output / RANGES_FILE).write_bytes(ranges)
    return index


def dashboard(baseline):
    tasks = read_tasks((ROOT / 'tasks.json').read_bytes())
    counts = Counter(task['state'] for task in tasks)
    cards = ''.join(f'<div><strong>{counts[state]}</strong><span>{state.title()}</span></div>'
                    for state in ('open', 'claimed', 'in review', 'verified'))
    rows = []
    for task in tasks:
        evidence = '—'
        if task['state'] == 'verified':
            url = escape(task['evidence'], quote=True)
            evidence = f'<a href="{url}">Review evidence</a> · {escape(task["reviewer"])}'
        elif task.get('evidence'):
            url = escape(task['evidence'], quote=True)
            evidence = f'<a href="{url}">Run evidence</a>'
        rows.append(f'<tr data-state="{escape(task["state"])}"><td><code>{task["id"]}</code></td>'
                    f'<td><b>{escape(task["title"])}</b><small>{escape(task["acceptance"])}</small></td>'
                    f'<td>{escape(task["area"])}</td><td>{escape(task["state"].title())}</td><td>{evidence}</td></tr>')
    page = (ROOT / 'dashboard.html').read_text(encoding='utf-8')
    output = ROOT / 'dist' / 'index.html'
    output.parent.mkdir(exist_ok=True)
    inventory = (ROOT / INVENTORY).read_bytes()
    packaged = json.loads(inventory)
    if (packaged['version'], packaged['archive_sha256']) != (baseline['version'], baseline['archive_sha256']):
        raise ValueError('Core library report does not match baseline.json')
    report = render_core_library(baseline, packaged['libraries'])
    (output.parent / INVENTORY).write_bytes(inventory)
    discovery = publish_range_index(baseline, output.parent)
    catalog = read_matches((ROOT / CATALOG).read_bytes(), baseline, ROOT)
    metrics = core_progress(baseline, tasks, catalog['functions'])
    metrics['discovery_index'] = dict(manifest=MANIFEST_FILE, unique_ranges=discovery['unique_ranges'],
                                      covered_bytes=discovery['covered_bytes'])
    reference_rows = []
    for kind, stats in metrics['references'].items():
        verified_mb = stats['verified_bytes'] / 1_000_000
        enrolled_mb = stats['enrolled_bytes'] / 1_000_000
        reference_rows.append(f'<tr><th scope="row">{kind.title()}</th>'
                              f'<td>{stats["verified_functions"]:,} / {stats["enrolled_functions"]:,}</td>'
                              f'<td>{stats["verified_bytes"]:,} / {stats["enrolled_bytes"]:,}'
                              f'<small>{verified_mb:.6f} / {enrolled_mb:.6f} MB</small></td></tr>')
    (output.parent / 'progress.json').write_text(json.dumps(metrics, indent=2) + '\n', encoding='utf-8')
    (output.parent / CATALOG).write_text(json.dumps(catalog, indent=2) + '\n', encoding='utf-8')
    brief = (ROOT / 'AGENT_BRIEF.txt').read_text(encoding='utf-8')
    (output.parent / 'agent.txt').write_text(brief, encoding='utf-8')
    packets = output.parent / 'functions'
    packets.mkdir(exist_ok=True)
    entries = []
    for entry in catalog['functions']:
        identifier = entry['id']
        kind = 'Analysis reference' if entry.get('reference_kind') == 'analysis' else 'Archive reference'
        label = 'Open'
        submission = (f'<a href="https://github.com/6Mouse/hcr2-research/pulls?q=is%3Apr+is%3Aopen+'
                      f'{identifier}+in%3Atitle">Check open pull requests</a> · '
                      f'<a href="https://github.com/6Mouse/hcr2-research/blob/main/MATCHING.md#contribute">'
                      f'How to submit {identifier}</a>')
        if entry.get('verified_on'):
            label = f'Verified · {entry["verified_on"]}'
            submission = f'<a href="{escape(entry["evidence"], quote=True)}">Review evidence</a>'
        context_links = ''
        if entry.get('context'):
            header, context = context_paths(entry['context'])
            context_links = (f' · <a href="{PROJECT_URL}/blob/main/{header.as_posix()}">Shared header</a>'
                             f' · <a href="{PROJECT_URL}/blob/main/{context.as_posix()}">Source and symbols</a>')
        offset = f'0x{entry["file_offset"]:x}'
        claim_params = urlencode(dict(template='function-claim.yml', title=f'[Function claim] {offset}',
                                      target=identifier, provenance=f'{identifier} · {kind} · {offset}'))
        claim = f'<a href="{PROJECT_URL}/issues/new?{escape(claim_params, quote=True)}">Claim for research</a>'
        (packets / f'{identifier}.txt').write_text(format_task(entry), encoding='utf-8')
        entries.append(f'<li id="{identifier}"><details><summary><strong>{identifier}</strong> · '
                       f'<code>{entry["symbol"]}</code> · {entry["bytes"]:,} bytes · {kind} · {label}</summary>'
                       f'<p>{escape(entry["note"])}</p><p>File offset <code>0x{entry["file_offset"]:x}</code> · '
                       f'SHA-256 <code>{entry["sha256"]}</code></p>'
                       f'<p>Candidate <code>{candidate_path(identifier).as_posix()}</code></p>'
                       f'<p><a href="functions/{identifier}.txt">Task brief for {identifier}</a>{context_links} · '
                       f'{claim} · {submission}</p></details></li>')
    for key, value in {'BASELINE': escape(f'{baseline["version"]} · {baseline["abi"]}'),
                       'HASH': escape(baseline['engine_sha256']), 'CARDS': cards, 'ROWS': '\n'.join(rows),
                       'CORE_LIBRARY': report, 'REFERENCE_ROWS': '\n'.join(reference_rows),
                       'INDEX_COUNT': f'{discovery["unique_ranges"]:,}',
                       'INDEX_BYTES': f'{discovery["covered_bytes"] / 1_000_000:.6f}',
                       'INDEX_MANIFEST': MANIFEST_FILE, 'INDEX_RANGES': RANGES_FILE,
                       'VERIFIED_FUNCTIONS': str(metrics['verified_functions']),
                       'ENROLLED_FUNCTIONS': str(metrics['enrolled_functions']),
                       'AGENT_BRIEF': escape(brief.strip()),
                       'MATCHES': ''.join(entries) or '<li>Waiting for the first verified reference.</li>'}.items():
        page = page.replace('%%' + key + '%%', value)
    output.write_text(page, encoding='utf-8')
    print(output)


def render_core_library(baseline, libraries):
    if len(libraries) != 1:
        raise ValueError('The report must contain exactly the pinned core library.')
    engine, = libraries
    if (engine['abi'], engine['apk'], engine['entry'], engine['sha256']) != (
            baseline['abi'], baseline['arm64_entry'], baseline['engine_entry'], baseline['engine_sha256']):
        raise ValueError('The core library report does not match the pinned reference.')
    frame_entries = engine['eh_frame_index_entries']
    frames = f'{frame_entries:,}' if frame_entries is not None else 'unavailable'
    size = engine['executable_load_file_bytes']
    return (f'<p>The core library file is <strong>{engine["file_bytes"]:,} bytes</strong> and reports '
            f'<strong>{frames}</strong> unwind index entries. Its file-backed executable segments total '
            f'<strong>{size / 1_000_000:.6f} MB</strong> ({size:,} bytes).</p>')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    verify = commands.add_parser('verify-release', help='Verify the original base and ARM64 split in a local APKS archive')
    verify.add_argument('archive', type=Path)
    verify.add_argument('--exact-archive', action='store_true',
                        help='Also require the entire archive to match the shared fingerprint')
    diff = commands.add_parser('compare', help='Compare two local artifacts byte for byte')
    diff.add_argument('reference', type=Path)
    diff.add_argument('candidate', type=Path)
    commands.add_parser('dashboard', help='Validate task data and render the local dashboard')
    commands.add_parser('check', help='Run the starter checks without the APK or Android NDK')
    args = parser.parse_args()
    try:
        baseline = json.loads((ROOT / 'baseline.json').read_text(encoding='utf-8'))
        if args.command == 'check':
            subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests'],
                           cwd=ROOT, check=True, timeout=30)
            dashboard(baseline)
            return 0
        if args.command == 'dashboard':
            dashboard(baseline)
            return 0
        report = (compare(args.reference, args.candidate) if args.command == 'compare'
                  else verify_release(args.archive, baseline))
        if args.command == 'verify-release' and args.exact_archive:
            report['match'] = report['match'] and report['archive_match']
        print(json.dumps(report, indent=2))
        return 0 if report['match'] else 1
    except (OSError, BadZipFile, KeyError, ValueError, subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
