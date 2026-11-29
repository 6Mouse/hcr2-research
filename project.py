"""Local baseline verification, exact comparison, and dashboard generation."""
import argparse
from collections import Counter
import hashlib
from html import escape
import json
from pathlib import Path
import re
from shutil import copyfile
import subprocess
import sys
from tempfile import SpooledTemporaryFile
from urllib.parse import urlparse
from zipfile import BadZipFile, ZipFile

from core_matches import CATALOG, counts as match_counts, format_task, read_matches
from tools.discovery_catalog import ORIGINS_FILE, build_discovery_catalog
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
    return dict(scope='hcr2-1.76.1-arm64-game-functions', version=baseline['version'], abi=baseline['abi'],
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
    return index, ranges


def dashboard(baseline):
    tasks = read_tasks((ROOT / 'tasks.json').read_bytes())
    page = (ROOT / 'dashboard.html').read_text(encoding='utf-8')
    output = ROOT / 'dist' / 'index.html'
    output.parent.mkdir(exist_ok=True)
    for asset in ('site.css', 'catalog.js', 'join.js'):
        copyfile(ROOT / 'web' / asset, output.parent / asset)
    for slug in ('legal', 'standards', 'join', 'catalog', 'historical'):
        route = output.parent / slug
        route.mkdir(exist_ok=True)
        copyfile(ROOT / 'web' / f'{slug}.html', route / 'index.html')
    inventory = (ROOT / INVENTORY).read_bytes()
    packaged = json.loads(inventory)
    if (packaged['version'], packaged['archive_sha256']) != (baseline['version'], baseline['archive_sha256']):
        raise ValueError('Core library report does not match baseline.json')
    validate_core_library(baseline, packaged['libraries'])
    (output.parent / INVENTORY).write_bytes(inventory)
    discovery, ranges = publish_range_index(baseline, output.parent)
    catalog = read_matches((ROOT / CATALOG).read_bytes(), baseline, ROOT)
    origins = json.loads((ROOT / INDEX_DIR / ORIGINS_FILE).read_bytes())
    public_index = build_discovery_catalog(ranges, discovery, catalog['functions'], origins)
    discovery_catalog = 'discovery_catalog.json'
    (output.parent / discovery_catalog).write_text(
        json.dumps(public_index, separators=(',', ':')) + '\n', encoding='utf-8'
    )
    metrics = core_progress(baseline, tasks, catalog['functions'])
    metrics['discovery_index'] = dict(manifest=MANIFEST_FILE, catalog=discovery_catalog,
                                      unique_ranges=discovery['unique_ranges'],
                                      covered_bytes=discovery['covered_bytes'])
    reference_rows = []
    for kind, stats in metrics['references'].items():
        if not stats['enrolled_functions']:
            continue
        verified_mb = stats['verified_bytes'] / 1_000_000
        enrolled_mb = stats['enrolled_bytes'] / 1_000_000
        reference_rows.append(f'<li>{kind.title()} reference · {stats["verified_bytes"]:,} / '
                              f'{stats["enrolled_bytes"]:,} bytes verified '
                              f'({verified_mb:.6f} / {enrolled_mb:.6f} MB)</li>')
    (output.parent / 'progress.json').write_text(json.dumps(metrics, indent=2) + '\n', encoding='utf-8')
    (output.parent / CATALOG).write_text(json.dumps(catalog, indent=2) + '\n', encoding='utf-8')
    brief = (ROOT / 'AGENT_BRIEF.txt').read_text(encoding='utf-8')
    (output.parent / 'agent.txt').write_text(brief, encoding='utf-8')
    packets = output.parent / 'functions'
    packets.mkdir(exist_ok=True)
    current_packets = {f'{entry["id"]}.txt' for entry in catalog['functions']}
    for stale in packets.glob('ARM64-*.txt'):
        if re.fullmatch(r'ARM64-\d{3,}\.txt', stale.name) and stale.name not in current_packets:
            stale.unlink()
    entries = []
    for entry in catalog['functions']:
        identifier = entry['id']
        state = 'Verified' if entry.get('verified_on') else 'Open'
        (packets / f'{identifier}.txt').write_text(format_task(entry), encoding='utf-8')
        entries.append(f'<li id="{identifier}"><a href="functions/{identifier}.txt">{identifier} '
                       f'<code>{entry["symbol"]}</code></a> · {entry["bytes"]:,} bytes · {state}</li>')
    for key, value in {'BASELINE': escape(f'{baseline["version"]} · {baseline["abi"]}'),
                       'REFERENCE_ROWS': '\n'.join(reference_rows) or '<li>No enrolled reference bytes.</li>',
                       'VERIFIED_FUNCTIONS': str(metrics['verified_functions']),
                       'ENROLLED_FUNCTIONS': str(metrics['enrolled_functions']),
                       'MATCHES': ''.join(entries) or '<li>Waiting for the first verified reference.</li>'}.items():
        page = page.replace('%%' + key + '%%', value)
    output.write_text(page, encoding='utf-8')
    print(output)


def validate_core_library(baseline, libraries):
    if len(libraries) != 1:
        raise ValueError('The report must contain exactly the pinned core library.')
    engine, = libraries
    if (engine['abi'], engine['apk'], engine['entry'], engine['sha256']) != (
            baseline['abi'], baseline['arm64_entry'], baseline['engine_entry'], baseline['engine_sha256']):
        raise ValueError('The core library report does not match the pinned reference.')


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
