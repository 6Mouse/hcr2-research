import struct
import unittest

from tools.index_unwind import PT_GNU_EH_FRAME, unwind_ranges


def sample_elf():
    data = bytearray(0x200)
    data[:7] = b'\x7fELF\x02\x01\x01'
    struct.pack_into('<HHIQQQIHHHHHH', data, 16, 3, 183, 1, 0, 64, 0, 0, 64, 56, 2, 0, 0, 0)
    struct.pack_into('<IIQQQQQQ', data, 64, 1, 5, 0, 0x2000, 0, len(data), len(data), 0)
    struct.pack_into('<IIQQQQQQ', data, 120, PT_GNU_EH_FRAME, 4, 0x100, 0x2100, 0, 20, 20, 0)
    struct.pack_into('<BBBBiIii', data, 0x100, 1, 0x1B, 3, 0x3B, 0x3C, 1, -0x20, 0x54)
    cie_body = b'\x01zR\x00\x01\x7c\x1e\x01\x1b'
    struct.pack_into('<II', data, 0x140, 4 + len(cie_body), 0)
    data[0x148:0x148 + len(cie_body)] = cie_body
    struct.pack_into('<IIii', data, 0x154, 12, 0x18, -0x7C, 0x18)
    return data


class UnwindIndexTests(unittest.TestCase):
    def test_unwind_table_reports_distinct_address_and_file_offset(self):
        self.assertEqual(unwind_ranges(sample_elf()), (1, [(0x20E0, 0xE0, 0x18)]))

    def test_unwind_table_must_agree_with_frame_record(self):
        data = sample_elf()
        struct.pack_into('<i', data, 0x10C, -0x1C)
        with self.assertRaisesRegex(ValueError, 'FDE disagrees'):
            unwind_ranges(data)
