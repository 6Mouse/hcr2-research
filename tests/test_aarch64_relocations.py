import unittest
from struct import pack

from tools.aarch64_relocations import relocate, resolve, validate_sites


SITE = dict(offset=4, kind='R_AARCH64_JUMP26', symbol='helper', target_address=0x1040, addend=0)
ENTRY = dict(id='test-relocation', virtual_address=0x1000, bytes=8, relocations=[SITE])
CODE = pack('<II', 0xd503201f, 0x14000000)


class Aarch64RelocationTests(unittest.TestCase):
    def test_branch_keeps_the_opcode_and_resolves_against_its_own_address(self):
        validate_sites(ENTRY)
        self.assertEqual(resolve(CODE, ENTRY, {4: (282, 'helper', 0)}),
                         pack('<II', 0xd503201f, 0x1400000f))

    def test_each_catalogued_site_and_symbol_must_match(self):
        for actual in ({}, {0: (282, 'helper', 0)}, {4: (283, 'helper', 0)},
                       {4: (282, 'other', 0)}, {4: (282, 'helper', 4)}):
            with self.subTest(actual=actual), self.assertRaisesRegex(ValueError, 'Relocation sites'):
                resolve(CODE, ENTRY, actual)
        with self.assertRaisesRegex(ValueError, 'repeated'):
            validate_sites({**ENTRY, 'relocations': [SITE, SITE]})
        with self.assertRaisesRegex(ValueError, 'invalid relocation metadata'):
            validate_sites({**ENTRY, 'relocations': {}})

    def test_addressing_modes_encode_the_reviewed_immediates(self):
        self.assertEqual(relocate(0x10000000, 274, 0x1000, 0x1004), 0x10000020)
        self.assertEqual(relocate(0x90000000, 275, 0x40000c, 0x404078), 0x90000020)
        self.assertEqual(relocate(0x91000000, 277, 0, 0x456), 0x91115800)
        self.assertEqual(relocate(0xf9000000, 286, 0, 0x404078), 0xf9003c00)
        self.assertEqual(relocate(0xf9400000, 312, 0, 0x404078), 0xf9403c00)

    def test_invalid_instructions_and_targets_cannot_pass(self):
        with self.assertRaisesRegex(ValueError, 'instruction'):
            relocate(0x94000000, 282, 0x1004, 0x1040)
        with self.assertRaisesRegex(ValueError, 'nonzero placeholder'):
            relocate(0x14000001, 282, 0x1004, 0x1040)
        with self.assertRaisesRegex(ValueError, 'out of range'):
            relocate(0x14000000, 282, 0, 1 << 27)
        with self.assertRaisesRegex(ValueError, 'unaligned'):
            relocate(0xf9400000, 312, 0, 0x404077)
