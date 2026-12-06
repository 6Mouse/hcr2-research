from contextlib import redirect_stderr, redirect_stdout
import hashlib
from io import StringIO
import json
from pathlib import Path
from struct import pack_into
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from core_matches import GAME_SCOPE, counts, format_task, read_matches
from tools.automatic_matches import find_owner_merges, mark_verified
from tools.check_core_submission import submitted_candidate
from tools.ida_function_stats import merge_ranges
from tools.match_core import ByteMismatch, analysis_bytes, check, check_code, main as match_core_main
from tools.notify_core import update_message


BASELINE = dict(version='1.76.1', abi='arm64-v8a', engine_sha256='a' * 64)
CODE = b'\x1f\x20\x03\xd5'
ENTRY = dict(id='ARM64-001', symbol='example', file_offset=0x1000, bytes=len(CODE),
             sha256=hashlib.sha256(CODE).hexdigest(), note='Synthetic test range.',
             ownership_evidence='Original fixture authored for this test.')


def catalog(*entries):
    return json.dumps(dict(scope=GAME_SCOPE, version=BASELINE['version'], abi=BASELINE['abi'],
                           core_sha256=BASELINE['engine_sha256'], functions=entries))


class CoreMatchingTests(unittest.TestCase):
    def test_live_catalog_requires_game_provenance(self):
        with self.assertRaisesRegex(ValueError, 'game ownership evidence'):
            read_matches(catalog({**ENTRY, 'ownership_evidence': ''}), BASELINE)
        legacy = json.loads(catalog(ENTRY))
        del legacy['scope']
        with self.assertRaisesRegex(ValueError, 'game-authored'):
            read_matches(json.dumps(legacy), BASELINE)
        self.assertEqual(read_matches(json.dumps(legacy), BASELINE, allow_legacy=True)['functions'], [ENTRY])

    def test_ida_function_ranges_do_not_double_count_shared_tails(self):
        chunks = [(8, 12), (0, 4), (8, 12), (2, 6), (12, 16), (20, 20)]
        self.assertEqual(merge_ranges(chunks), [(0, 6), (8, 16)])

    def test_only_recorded_matches_count(self):
        verified = {**ENTRY, 'verified_on': '2026-11-28', 'evidence': 'https://example.com/pull/1'}
        open_entry = {**ENTRY, 'id': 'ARM64-002', 'symbol': 'other', 'file_offset': 0x1004}
        entries = read_matches(catalog(verified, open_entry), BASELINE)['functions']
        self.assertEqual(counts(entries), dict(enrolled_functions=2, verified_functions=1,
                                              enrolled_machine_code_bytes=8, verified_machine_code_bytes=4,
                                              enrolled_analysis_bytes=0, verified_analysis_bytes=0))
        self.assertIn('New match: ARM64-001 · 4 bytes', update_message([], [], [], entries))
        self.assertEqual(update_message([], [], entries, entries), '')

    def test_ranges_must_match_the_pinned_core_and_count_once(self):
        other = {**ENTRY, 'id': 'ARM64-002', 'symbol': 'other'}
        with self.assertRaisesRegex(ValueError, 'overlap'):
            read_matches(catalog(ENTRY, other), BASELINE)
        with self.assertRaisesRegex(ValueError, 'pinned'):
            read_matches(catalog(ENTRY), {**BASELINE, 'abi': 'armeabi-v7a'})

    def test_length_digest_and_exact_reference_checks(self):
        check_code(CODE, ENTRY, CODE)
        with self.assertRaisesRegex(ValueError, 'mismatch'):
            check_code(bytes(4), ENTRY)
        with self.assertRaisesRegex(ValueError, 'local reference bytes'):
            check_code(CODE, ENTRY, bytes(4))

    def test_local_reference_mismatch_reports_first_offset_and_lengths(self):
        examples = (
            (CODE[:2] + b'\x00' + CODE[3:], CODE, 2),
            (CODE[:2], CODE, 2),
            (CODE, CODE + b'\x00', 4),
        )
        for candidate, reference, offset in examples:
            with self.subTest(candidate=candidate, reference=reference):
                with self.assertRaises(ByteMismatch) as mismatch:
                    check_code(candidate, ENTRY, reference)
                self.assertIn(f'First differing byte at function offset +{offset:#x}', str(mismatch.exception))
                self.assertIn(f'reference {len(reference)} bytes, compiled {len(candidate)} bytes',
                              str(mismatch.exception))
        with self.assertRaises(ByteMismatch) as mismatch:
            check_code(bytes(4), ENTRY)
        self.assertNotIn('First differing byte', str(mismatch.exception))

    def test_leaf_frame_pointer_setting_is_explicit_in_task_brief(self):
        entries = read_matches(catalog({**ENTRY, 'retain_leaf_frame_pointer': True}), BASELINE)['functions']
        self.assertIn('keeps frame pointers in leaf functions', format_task(entries[0]))
        self.assertNotIn('keeps frame pointers in leaf functions', format_task(ENTRY))
        with self.assertRaisesRegex(ValueError, 'boolean leaf frame pointer setting'):
            read_matches(catalog({**ENTRY, 'retain_leaf_frame_pointer': 'true'}), BASELINE)

    def test_post_ra_scheduler_setting_is_explicit_in_task_brief(self):
        entries = read_matches(catalog({**ENTRY, 'disable_post_ra_scheduler': True}), BASELINE)['functions']
        self.assertIn('disables scheduling after register allocation', format_task(entries[0]))
        self.assertNotIn('disables scheduling after register allocation', format_task(ENTRY))
        with self.assertRaisesRegex(ValueError, 'boolean post-register-allocation scheduler setting'):
            read_matches(catalog({**ENTRY, 'disable_post_ra_scheduler': 'false'}), BASELINE)

    def test_analysis_matches_cannot_increase_archive_progress(self):
        entry = {**ENTRY, 'reference_kind': 'analysis', 'verified_on': '2026-11-28',
                 'evidence': 'https://example.com/pull/1'}
        with self.assertRaisesRegex(ValueError, 'pinned analysis image'):
            read_matches(catalog(entry), BASELINE)
        data = json.loads(catalog(entry))
        data['analysis_image_sha256'] = 'b' * 64
        rows = read_matches(json.dumps(data), BASELINE)['functions']
        metrics = counts(rows)
        self.assertEqual(metrics['verified_machine_code_bytes'], 0)
        self.assertEqual(metrics['verified_analysis_bytes'], len(CODE))
        self.assertIn('analysis reference', update_message([], [], [], rows))

    def test_analysis_enrollment_pins_a_range_in_the_existing_image(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            image = root / 'local.elf'
            offset = 120
            elf = bytearray(offset)
            elf[:6] = b'\x7fELF\x02\x01'
            pack_into('<H', elf, 18, 183)
            pack_into('<Q', elf, 32, 64)
            pack_into('<HH', elf, 54, 56, 1)
            pack_into('<IIQQQQQQ', elf, 64, 1, 5, offset, offset, 0, len(CODE), len(CODE), 4)
            pinned = bytes(elf) + CODE
            (root / 'baseline.json').write_text(json.dumps(BASELINE), encoding='utf-8')
            path = root / 'core_matches.json'
            original = json.loads(catalog())
            original['analysis_image_sha256'] = hashlib.sha256(pinned).hexdigest()
            path.write_text(json.dumps(original), encoding='utf-8')
            args = ['match_core', 'enroll', 'ARM64-123', '--offset', str(offset), '--size', str(len(CODE)),
                    '--note', 'Synthetic range.', '--ownership-evidence', 'Synthetic fixture.',
                    '--analysis-image', str(image)]
            error = StringIO()
            with (patch('tools.match_core.ROOT', root), patch('sys.argv', args),
                  redirect_stderr(error), redirect_stdout(StringIO())):
                image.write_bytes(pinned + b'\x00')
                self.assertEqual(match_core_main(), 1)
                self.assertIn('differs from the pinned SHA-256', error.getvalue())
                self.assertEqual(json.loads(path.read_bytes()), original)
                image.write_bytes(pinned)
                self.assertEqual(match_core_main(), 0)
            updated = json.loads(path.read_bytes())
            entry, = updated['functions']
            self.assertEqual(entry['reference_kind'], 'analysis')
            self.assertEqual(entry['sha256'], hashlib.sha256(CODE).hexdigest())
            self.assertEqual(analysis_bytes(image, updated, entry), CODE)

    def test_public_candidate_pr_can_change_only_the_enrolled_source(self):
        path = 'matching/candidates/ARM64-001.cpp'
        title = '[ARM64-001] Match example'
        self.assertEqual(submitted_candidate([path], {'ARM64-001'}, title), path)
        for paths, ids in (([path], set()), ([path, 'core_matches.json'], {'ARM64-001'}),
                           (['notes/HCR2-001-check.md'], {'ARM64-001'})):
            with self.subTest(paths=paths, ids=ids), self.assertRaises(ValueError):
                submitted_candidate(paths, ids, title)

    def test_central_check_routes_only_enrolled_candidate_prs_to_the_compiler(self):
        candidate = 'matching/candidates/ARM64-001.cpp'
        ids = {'ARM64-001'}
        title = '[ARM64-001] Match example'
        self.assertEqual(submitted_candidate([candidate], ids, title), candidate)
        self.assertIsNone(submitted_candidate(['README.md'], ids, 'Maintain', allow_maintenance=True))
        with self.assertRaisesRegex(ValueError, 'title'):
            submitted_candidate([candidate], ids, 'Maintain', allow_maintenance=True)
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            submitted_candidate([], ids, title)

    def test_central_summary_shows_both_digests_on_a_mismatch(self):
        actual = bytes(len(CODE))
        with TemporaryDirectory() as temp, patch('tools.match_core.compile_candidate', return_value=actual):
            summary = Path(temp) / 'summary.md'
            with self.assertRaises(ByteMismatch):
                check(ENTRY, Path('example.cpp'), (), {}, summary=summary)
            report = summary.read_text(encoding='utf-8')
        self.assertIn('**Byte mismatch**', report)
        self.assertIn(f'`{ENTRY["sha256"]}` | `{hashlib.sha256(actual).hexdigest()}`', report)

    def test_central_check_uses_headers_from_the_verifier_checkout(self):
        source = Path('fork') / 'example.cpp'
        compiler = ('clang', 'objcopy', 'readelf')
        dump = '  [ 4] .text.example PROGBITS \n  1: 0 4 FUNC GLOBAL DEFAULT 4 example\n'
        with (patch('tools.match_core.compile_fixture', return_value=(bytes(), CODE)) as compile_fixture,
              patch('tools.match_core.subprocess.check_output', return_value=dump)):
            check(ENTRY, source, compiler, {'flags': []})
        self.assertEqual(compile_fixture.call_args.args[0], source)
        self.assertEqual(compile_fixture.call_args.args[-1]['flags'], ['-Dsub_1000=example'])
        self.assertEqual(compile_fixture.call_args.kwargs['include_dir'],
                         Path(__file__).resolve().parents[1] / 'matching' / 'include')
        self.assertIn('example or sub_1000', format_task(ENTRY))

    def test_diagnostics_retains_only_the_candidate_object_on_byte_mismatch(self):
        source = Path('example.cpp')
        compiler = ('clang', 'objcopy', 'readelf')
        compiled_object = b'candidate object'
        dump = '  [ 4] .text.example PROGBITS \n  1: 0 4 FUNC GLOBAL DEFAULT 4 example\n'

        def compile_fixture(_, output, *args, **kwargs):
            output.mkdir()
            (output / 'fixture.o').write_bytes(compiled_object)
            (output / 'fixture.text').write_bytes(bytes(4))
            return compiled_object, bytes(4)

        with (TemporaryDirectory() as temp,
              patch('tools.match_core.compile_fixture', side_effect=compile_fixture) as compile_mock,
              patch('tools.match_core.subprocess.check_output', return_value=dump)):
            diagnostics = Path(temp) / 'diagnostics'
            with self.assertRaises(ByteMismatch):
                check(ENTRY, source, compiler, {'flags': []}, CODE, diagnostics_dir=diagnostics)
            self.assertEqual(list(diagnostics.iterdir()), [diagnostics / 'candidate.o'])
            self.assertEqual((diagnostics / 'candidate.o').read_bytes(), compiled_object)
            with self.assertRaisesRegex(ValueError, 'already exists'):
                check(ENTRY, source, compiler, {'flags': []}, CODE, diagnostics_dir=diagnostics)
            self.assertEqual((diagnostics / 'candidate.o').read_bytes(), compiled_object)
            compile_mock.assert_called_once()

    def test_diagnostics_retains_object_after_post_compile_failure(self):
        def compile_fixture(_, output, *args, **kwargs):
            output.mkdir()
            (output / 'fixture.o').write_bytes(b'candidate object')
            raise ValueError('Relocations must be approved')

        with (TemporaryDirectory() as temp,
              patch('tools.match_core.compile_fixture', side_effect=compile_fixture)):
            diagnostics = Path(temp) / 'diagnostics'
            with self.assertRaisesRegex(ValueError, 'Relocations must be approved'):
                check(ENTRY, Path('example.cpp'), ('clang', 'objcopy', 'readelf'), {'flags': []},
                      diagnostics_dir=diagnostics)
            self.assertEqual((diagnostics / 'candidate.o').read_bytes(), b'candidate object')

    def test_owner_only_publication_can_record_a_core_candidate_once(self):
        repo = '6Mouse/hcr2-research'
        path = 'matching/candidates/ARM64-001.cpp'
        pr = {'merged_at': '2026-11-28T11:00:00Z', 'merged_by': {'login': '6Mouse'},
              'base': {'ref': 'main', 'repo': {'full_name': repo}}, 'merge_commit_sha': 'merge',
              'changed_files': 1, 'title': '[ARM64-001] Match example'}
        responses = {'commits/merge/pulls': [{'number': 11}], 'pulls/11': pr,
                     'pulls/11/files': [{'filename': path, 'status': 'added', 'sha': 'blob'}]}
        with (patch('tools.automatic_matches.git', side_effect=['100644 blob blob', 'merge'] * 2),
              patch('tools.automatic_matches.github', side_effect=lambda repo, endpoint: responses[endpoint])):
            approved = find_owner_merges(repo, {ENTRY['id']: path})
            self.assertEqual(approved, {ENTRY['id']: 11})
            pr['merged_by']['login'] = 'SomeoneElse'
            self.assertEqual(find_owner_merges(repo, {ENTRY['id']: path}), {})
        entries = [ENTRY.copy()]
        mark_verified(entries, approved, repo, '2026-11-28', date_field='verified_on')
        self.assertEqual(counts(entries)['verified_machine_code_bytes'], len(CODE))
        self.assertEqual(entries[0]['evidence'], f'https://github.com/{repo}/pull/11')
        with self.assertRaises(ValueError):
            mark_verified(entries, approved, repo, '2026-11-28', date_field='verified_on')
