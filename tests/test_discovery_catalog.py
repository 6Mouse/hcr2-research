from hashlib import sha256
import unittest

from tools.discovery_catalog import build_discovery_catalog
from tools.index_unwind import render_ranges


class DiscoveryCatalogTests(unittest.TestCase):
    def build(self, rows, *, matches=(), excluded=(), **manifest_changes):
        ranges = render_ranges(rows)
        manifest = dict(version='1.76.1', abi='arm64-v8a', library='lib/libcocos2dcpp.so',
                        engine_sha256='a' * 64, ranges_sha256=sha256(ranges).hexdigest(),
                        unique_ranges=len(rows), unique_starts=len({row[0] for row in rows}))
        return build_discovery_catalog(ranges, {**manifest, **manifest_changes}, matches,
                                       dict(engine_sha256='a' * 64, excluded=excluded))

    def test_publishes_ranges_and_overlays_exact_matches_and_origins(self):
        catalog = self.build(
            [(0x1000, 0x400, 16), (0x100c, 0x40c, 20), (0x1020, 0x420, 12), (0x1030, 0x430, 4)],
            matches=[dict(file_offset=0x40c, bytes=20, id='ARM64-001'),
                     dict(file_offset=0x420, bytes=12, id='ARM64-002', verified_on='2026-11-29'),
                     dict(file_offset=0x400, bytes=12, id='ARM64-003')],
            excluded=[dict(file_offset=0x430, bytes=4, reason='Upstream library')])
        self.assertEqual(catalog['counts'], dict(unreviewed=1, enrolled=1, verified=1, excluded=1))
        self.assertEqual(catalog['entries'], [
            dict(name='sub_400', virtual_address=0x1000, file_offset=0x400, bytes=16, state='unreviewed'),
            dict(name='sub_40c', virtual_address=0x100c, file_offset=0x40c, bytes=20, state='enrolled',
                 task_id='ARM64-001'),
            dict(name='sub_420', virtual_address=0x1020, file_offset=0x420, bytes=12, state='verified',
                 task_id='ARM64-002'),
            dict(name='sub_430', virtual_address=0x1030, file_offset=0x430, bytes=4, state='excluded',
                 reason='Upstream library'),
        ])

    def test_rejects_unordered_duplicate_and_unaligned_ranges(self):
        for second in ((0x1000, 0x808, 8), (0x1008, 0x800, 8), (0x1008, 0x805, 8), (0x1008, 0x808, 3)):
            with self.subTest(second=second), self.assertRaisesRegex(ValueError, 'invalid unwind range'):
                self.build([(0x1000, 0x800, 8), second])

    def test_rejects_stale_manifests_and_inaccurate_exclusions(self):
        rows = [(0x1000, 0x800, 8)]
        with self.assertRaisesRegex(ValueError, 'pinned unwind table'):
            self.build(rows, ranges_sha256='0' * 64)
        with self.assertRaisesRegex(ValueError, 'row count differs'):
            self.build(rows, unique_ranges=2)
        with self.assertRaisesRegex(ValueError, 'different stock library'):
            self.build(rows, engine_sha256='0' * 64)
        with self.assertRaisesRegex(ValueError, 'missing from the unwind index'):
            self.build(rows, excluded=[dict(file_offset=0x800, bytes=4, reason='Imported')])
        with self.assertRaisesRegex(ValueError, 'outside the matching catalog'):
            self.build(rows, matches=[dict(file_offset=0x804, bytes=4, id='ARM64-001')],
                       excluded=[dict(file_offset=0x800, bytes=8, reason='Imported')])
