"""Enroll and check isolated functions against the original ARM64 core."""
import argparse
from datetime import date
from io import BytesIO
import json
import os
from pathlib import Path
import re
from shutil import copyfileobj
from struct import unpack_from
import subprocess
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from core_matches import CATALOG, candidate_path, format_task, offset_symbol, read_matches
from project import digest, verify_release
from tools.aarch64_relocations import read_sites, resolve, validate_sites
from tools.automatic_matches import find_owner_merges, mark_verified
from tools.verify_fixture import FIXTURE, ROOT, compile_fixture, default_ndk, load_spec, sha, tools


SHARED_INCLUDE = ROOT / 'matching' / 'include'


def in_executable_segment(core, offset, size):
    header = core.read(64)
    if len(header) != 64 or header[:6] != b'\x7fELF\x02\x01' or unpack_from('<H', header, 18)[0] != 183:
        return False
    table = unpack_from('<Q', header, 32)[0]
    stride, count = unpack_from('<HH', header, 54)
    if stride < 56:
        return False
    for index in range(count):
        core.seek(table + index * stride)
        segment = core.read(56)
        if len(segment) != 56:
            return False
        kind, flags, start, _, _, length, _, _ = unpack_from('<IIQQQQQQ', segment)
        if kind == 1 and (flags & 1) and start <= offset and offset + size <= start + length:
            return True
    return False


def reference_bytes(archive, baseline, entry):
    if entry.get('reference_kind') == 'analysis':
        raise ValueError('This task uses the pinned analysis image. Use --analysis-image for a direct comparison.')
    fingerprint = verify_release(archive, baseline)
    if not (fingerprint['match'] and fingerprint['archive_match']):
        raise ValueError('Use the pinned 1.76.1 APKS archive from baseline.json.')
    with (ZipFile(archive) as outer, ZipFile(BytesIO(outer.read(baseline['arm64_entry']))) as split,
          split.open(baseline['engine_entry']) as core):
        offset, size = entry['file_offset'], entry['bytes']
        if offset + size > split.getinfo(baseline['engine_entry']).file_size:
            raise ValueError('The range falls outside the pinned library.')
        if not in_executable_segment(core, offset, size):
            raise ValueError('The range must be inside one file-backed ARM64 executable segment.')
        core.seek(offset)
        return core.read(size)


def read_analysis_range(image, catalog, entry):
    if entry.get('reference_kind') != 'analysis':
        raise ValueError('This task uses the original archive. Use --archive for a direct comparison.')
    with image.open('rb') as reference:
        if digest(reference) != catalog['analysis_image_sha256']:
            raise ValueError('The local analysis image differs from the pinned SHA-256.')
        reference.seek(0)
        offset, size = entry['file_offset'], entry['bytes']
        if not in_executable_segment(reference, offset, size):
            raise ValueError('The range must be inside one file-backed ARM64 executable segment.')
        reference.seek(offset)
        code = reference.read(size)
    if len(code) != size:
        raise ValueError('The analysis range is shorter than its recorded size.')
    return code


def analysis_bytes(image, catalog, entry):
    code = read_analysis_range(image, catalog, entry)
    if sha(code) != entry['sha256']:
        raise ValueError('The function range does not match the pinned analysis digest.')
    return code


class ByteMismatch(ValueError):
    pass


def check_code(code, entry, reference=None):
    actual_hash = sha(code)
    difference = ''
    if reference is not None and code != reference:
        offset = next((index for index, (compiled, expected) in enumerate(zip(code, reference))
                       if compiled != expected), min(len(code), len(reference)))
        difference = (f' First differing byte at function offset +{offset:#x} '
                      f'(reference {len(reference)} bytes, compiled {len(code)} bytes).')
    if len(code) != entry['bytes'] or actual_hash != entry['sha256']:
        raise ByteMismatch(f'{entry["id"]} mismatch. Expected {entry["bytes"]} bytes · '
                           f'SHA-256 {entry["sha256"]}. Compiled {len(code)} bytes · SHA-256 {actual_hash}.'
                           f'{difference}')
    if difference:
        raise ByteMismatch(f'{entry["id"]}: the candidate differs from the local reference bytes.{difference}')


def compile_candidate(entry, source, compiler, spec, *, include_dir, diagnostics_dir=None):
    if diagnostics_dir is not None:
        try:
            diagnostics_dir.mkdir(parents=True)
        except FileExistsError as exc:
            raise ValueError(f'Diagnostics directory {diagnostics_dir} already exists. Choose a new path.') from exc
    with TemporaryDirectory(prefix='hcr2-core-match-') as temp:
        out = Path(temp) / 'candidate'
        symbol = entry['symbol']
        flags = list(spec['flags'])
        if entry.get('retain_leaf_frame_pointer'):
            flags.extend(['-fno-omit-frame-pointer', '-mno-omit-leaf-frame-pointer'])
        if entry.get('disable_post_ra_scheduler'):
            flags.extend(['-mllvm', '-enable-post-misched=false'])
        if 'file_offset' in entry:
            alias = offset_symbol(entry['file_offset'])
            if alias != symbol:
                # Compile the offset-based source name under the catalog symbol so it shares the declared ABI.
                flags.append(f'-D{alias}={symbol}')
        options = {**spec, 'symbol': symbol, 'flags': flags}
        relocations = bool(entry.get('relocations'))
        object_file = out / 'fixture.o'
        try:
            _, code = compile_fixture(source, out, *compiler, options, include_dir=include_dir,
                                      allow_relocations=relocations)
        finally:
            if diagnostics_dir is not None and object_file.is_file():
                artifact = diagnostics_dir / 'candidate.o'
                with object_file.open('rb') as compiled, artifact.open('xb') as retained:
                    copyfileobj(compiled, retained)
                print(f'Candidate object saved to {artifact}')
        dump = subprocess.check_output([compiler[2], '--wide', '--symbols', '--section-headers',
                                        object_file], text=True, timeout=15)
        section = re.search(rf'^\s*\[\s*(\d+)\]\s+\.text\.{symbol}\s+PROGBITS\s', dump, re.MULTILINE)
        declaration = (rf'^\s*\d+:\s+0+\s+{len(code)}\s+FUNC\s+GLOBAL\s+\S+\s+'
                       rf'{section[1] if section else "undefined"}\s+{symbol}\s*$')
        if not section or re.search(declaration, dump, re.MULTILINE) is None:
            raise ValueError(f'{entry["id"]}: expected one global function covering its code section.')
        if relocations:
            code = resolve(code, entry, read_sites(compiler[2], object_file, int(section[1])))
    return code


def check(entry, source, compiler, spec, reference=None, *, summary=None, include_dir=SHARED_INCLUDE,
          diagnostics_dir=None):
    code = None
    passed = False
    try:
        code = compile_candidate(entry, source, compiler, spec, include_dir=include_dir,
                                 diagnostics_dir=diagnostics_dir)
        check_code(code, entry, reference)
        passed = True
    finally:
        if summary is not None:
            observed_size = str(len(code)) if code is not None else 'Unavailable'
            observed_sha = sha(code) if code is not None else 'Unavailable'
            verdict = 'Exact match' if passed else ('Byte mismatch' if code is not None else 'Build or ELF check failed')
            with summary.open('a', encoding='utf-8') as output:
                print(f'## {entry["id"]} · `{entry["symbol"]}`\n\n**{verdict}**\n\n'
                      '| | Expected | Compiled |\n|---|---|---|\n'
                      f'| Machine code bytes | {entry["bytes"]} | {observed_size} |\n'
                      f'| SHA-256 | `{entry["sha256"]}` | `{observed_sha}` |\n\n'
                      'Only matches merged by the maintainer count toward public progress. '
                      'See the check log for diagnostics.', file=output)
    mode = 'exact local reference bytes' if reference is not None else 'pinned size and SHA-256'
    print(f'PASS {entry["id"]} · {entry["symbol"]} · {len(code)} bytes · {mode}')


def smoke_test(ndk):
    spec = load_spec(FIXTURE)
    compiler = tools(ndk or default_ndk(spec['ndk_package']), spec)
    entry = dict(id=spec['id'], symbol=spec['symbol'], bytes=spec['function_bytes'], sha256=spec['function_sha256'])
    include_dir = FIXTURE / 'include'
    check(entry, FIXTURE / 'candidate.cpp', compiler, spec, include_dir=include_dir)
    check({**entry, 'id': 'placeholder-smoke', 'file_offset': 0x1000}, FIXTURE / 'placeholder.cpp',
          compiler, spec, include_dir=include_dir)
    try:
        check(entry, FIXTURE / 'nonmatch.cpp', compiler, spec, include_dir=include_dir)
    except ByteMismatch:
        print('PASS: the central compiler check rejected the synthetic mismatch.')
    else:
        raise ValueError('The synthetic mismatch unexpectedly passed.')
    linked = json.loads((FIXTURE / 'relocation.json').read_bytes())
    validate_sites(linked)
    source = FIXTURE / 'relocation.cpp'
    check(linked, source, compiler, spec)
    linked['relocations'][0]['target_address'] += 4
    try:
        check(linked, source, compiler, spec)
    except ByteMismatch:
        print('PASS: the verifier rejected the synthetic branch with a changed destination.')
    else:
        raise ValueError('The altered branch unexpectedly matched.')


def save_catalog(path, catalog, baseline, original):
    updated = json.dumps(catalog, indent=2) + '\n'
    read_matches(updated, baseline, ROOT)
    with NamedTemporaryFile(dir=path.parent, delete=False) as output:
        temp = Path(output.name)
    try:
        temp.write_bytes(updated.encode('utf-8'))
        if path.read_bytes() != original:
            raise ValueError('The catalog changed during the check. Retry with the updated catalog.')
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('list', 'candidate-count', 'discover-approvals', 'apply-approvals'):
        commands.add_parser(name)
    task = commands.add_parser('task', help='Print instructions for one function')
    task.add_argument('id')
    enroll = commands.add_parser('enroll', help='Pin a reviewed range from a permitted local reference')
    enroll.add_argument('id')
    enroll.add_argument('symbol', nargs='?', help='Defaults to sub_<hex file offset>')
    enroll.add_argument('--offset', type=lambda value: int(value, 0), required=True)
    enroll.add_argument('--size', type=int, required=True)
    enroll.add_argument('--note', required=True, help='Explain how you verified the function boundary and role')
    enroll.add_argument('--ownership-evidence', required=True, help='Describe evidence that HCR2 owns the routine')
    check_one = commands.add_parser('check', help='Compile and verify one candidate')
    check_one.add_argument('id')
    check_one.add_argument('--candidate', type=Path)
    check_one.add_argument('--summary', type=Path, help='Append a Markdown verification report')
    check_one.add_argument('--diagnostics-dir', type=Path,
                           help='Save the emitted candidate.o in a new directory for local inspection')
    check_all = commands.add_parser('check-all', help='Check every candidate present in the working tree')
    smoke = commands.add_parser('smoke-test', help='Test the candidate verifier with original synthetic fixtures')
    record = commands.add_parser('record', help='Record a reviewed exact match in the local catalog')
    record.add_argument('id')
    record.add_argument('--evidence', required=True, help='URL of the reviewed PR or evidence')
    for command in (check_one, enroll, record):
        reference = command.add_mutually_exclusive_group(required=command is not check_one)
        reference.add_argument('--archive', type=Path, help='Use the pinned stock archive')
        reference.add_argument('--analysis-image', type=Path, help='Use the pinned local analysis ELF')
    for command in (check_one, check_all, record, smoke):
        command.add_argument('--ndk', type=Path, help='Location of the pinned Android NDK')
    args = parser.parse_args()
    try:
        if args.command == 'smoke-test':
            smoke_test(args.ndk)
            return 0
        baseline = json.loads((ROOT / 'baseline.json').read_bytes())
        path = ROOT / CATALOG
        original = path.read_bytes()
        catalog = read_matches(original, baseline, ROOT)
        entries = catalog['functions']
        available = [entry for entry in entries if (ROOT / candidate_path(entry['id'])).is_file()]
        if args.command == 'candidate-count':
            print(len(available))
        elif args.command == 'discover-approvals':
            paths = {entry['id']: candidate_path(entry['id']).as_posix()
                     for entry in available if not entry.get('verified_on')}
            print(json.dumps(find_owner_merges(os.environ['GITHUB_REPOSITORY'], paths), separators=(',', ':')))
        elif args.command == 'apply-approvals':
            approvals = json.loads(os.environ['MATCH_APPROVALS'])
            mark_verified(entries, approvals, os.environ['GITHUB_REPOSITORY'], date.today().isoformat(),
                          date_field='verified_on')
            save_catalog(path, catalog, baseline, original)
        elif args.command == 'list':
            for entry in entries:
                state = 'verified' if entry.get('verified_on') else 'open'
                kind = 'analysis reference' if entry.get('reference_kind') == 'analysis' else 'archive reference'
                print(f'{entry["id"]} | {entry["symbol"]} | {entry["bytes"]} bytes | {kind} | {state} | '
                      f'{candidate_path(entry["id"]).as_posix()}')
            if not entries:
                print('No original 1.76.1 core functions enrolled yet.')
        elif args.command == 'task':
            entry = next(entry for entry in entries if entry['id'] == args.id)
            print(format_task(entry), end='')
        elif args.command == 'enroll':
            entry = dict(id=args.id, symbol=args.symbol or offset_symbol(args.offset), file_offset=args.offset,
                         bytes=args.size, note=args.note, ownership_evidence=args.ownership_evidence,
                         sha256='0' * 64)
            if args.analysis_image:
                entry['reference_kind'] = 'analysis'
            entries.append(entry)
            read_matches(json.dumps(catalog), baseline, ROOT)
            if args.analysis_image:
                code = read_analysis_range(args.analysis_image, catalog, entry)
            else:
                code = reference_bytes(args.archive, baseline, entry)
            entry['sha256'] = sha(code)
            save_catalog(path, catalog, baseline, original)
            print(f'Enrolled {args.id}. Review and commit {CATALOG} to publish it.')
        else:
            if args.command == 'check-all' and not available:
                print('No enrolled candidates to compile.')
                return 0
            targets = available if args.command == 'check-all' else [
                next(entry for entry in entries if entry['id'] == args.id)]
            spec = json.loads((ROOT / 'toolchain.json').read_bytes())
            compiler = tools(args.ndk or default_ndk(spec['ndk_package']), spec)
            for entry in targets:
                if args.command == 'record' and entry.get('verified_on'):
                    raise ValueError(f'{entry["id"]} is already verified.')
                source = getattr(args, 'candidate', None) or ROOT / candidate_path(entry['id'])
                archive = getattr(args, 'archive', None)
                image = getattr(args, 'analysis_image', None)
                ref = None
                if archive:
                    ref = reference_bytes(archive, baseline, entry)
                elif image:
                    ref = analysis_bytes(image, catalog, entry)
                check(entry, source, compiler, spec, ref, summary=getattr(args, 'summary', None),
                      diagnostics_dir=getattr(args, 'diagnostics_dir', None))
            if args.command == 'record':
                targets[0].update(verified_on=date.today().isoformat(), evidence=args.evidence)
                save_catalog(path, catalog, baseline, original)
                print(f'Recorded {args.id}. Commit {CATALOG} to publish it.')
        return 0
    except StopIteration:
        print(f'Unknown function {args.id}. Use list to see enrolled functions.', file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, IndexError, BadZipFile, subprocess.SubprocessError) as exc:
        print(f'Core match check failed: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
