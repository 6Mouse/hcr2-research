"""Resolve reviewed AArch64 references before comparing one compiled function."""
import json
import re
from struct import pack_into, unpack_from
import subprocess


# These are ELF64 AArch64 RELA types. The catalog records the final destination,
# which is the PLT or GOT entry when the original code uses one.
KINDS = {
    'R_AARCH64_ADR_PREL_LO21': 274,
    'R_AARCH64_ADR_PREL_PG_HI21': 275,
    'R_AARCH64_ADD_ABS_LO12_NC': 277,
    'R_AARCH64_JUMP26': 282,
    'R_AARCH64_CALL26': 283,
    'R_AARCH64_LDST64_ABS_LO12_NC': 286,
    'R_AARCH64_ADR_GOT_PAGE': 311,
    'R_AARCH64_LD64_GOT_LO12_NC': 312,
}
ADDRESS_TYPES = {275, 311}


def validate_sites(entry):
    sites = entry.get('relocations', [])
    if 'relocations' not in entry and 'virtual_address' not in entry:
        return
    vaddr = entry.get('virtual_address')
    if (type(vaddr) is not int or not 0 <= vaddr <= (1 << 64) - entry['bytes'] or vaddr % 4 or
            not isinstance(sites, list)):
        raise ValueError(f'{entry["id"]}: invalid relocation metadata or virtual address.')
    offsets = set()
    for site in sites:
        if not isinstance(site, dict):
            raise ValueError(f'{entry["id"]}: invalid relocation site.')
        offset, target, addend = (site.get(key) for key in ('offset', 'target_address', 'addend'))
        kind, symbol = site.get('kind'), site.get('symbol')
        if (type(offset) is not int or offset % 4 or not 0 <= offset <= entry['bytes'] - 4 or offset in offsets or
                not isinstance(kind, str) or kind not in KINDS or not isinstance(symbol, str) or
                not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,99}', symbol) or
                type(target) is not int or type(addend) is not int or not -(1 << 63) <= addend < 1 << 63 or
                (KINDS[kind] in (311, 312) and addend != 0) or
                not 0 <= target < 1 << 64 or not 0 <= target + addend < 1 << 64):
            raise ValueError(f'{entry["id"]}: invalid or repeated relocation site.')
        offsets.add(offset)


def read_sites(readelf, path, code_section):
    data, = json.loads(subprocess.check_output(
        [readelf, '--elf-output-style=JSON', '--expand-relocs', '--relocs', '--sections', '--symbols', path],
        timeout=15))
    sections = {wrapper['Section']['Index']: wrapper['Section'] for wrapper in data['Sections']}
    symbols = [wrapper['Symbol'] for wrapper in data['Symbols']]
    if data['FileSummary']['Format'] != 'elf64-littleaarch64':
        raise ValueError('Expected an AArch64 ELF object.')
    actual = {}
    for group in data['Relocations']:
        section = sections[group['SectionIndex']]
        if section['Type']['Value'] != 4 or section['Info'] != code_section:
            raise ValueError('A relocation refers to a section outside the submitted function.')
        if sections[section['Link']]['Type']['Value'] != 2:
            raise ValueError('A function relocation must use the regular symbol table.')
        for wrapper in group['Relocs']:
            site = wrapper['Relocation']
            offset, index = site['Offset'], site['Symbol']['Value']
            if not 0 < index < len(symbols):
                raise ValueError('Relocation symbol index is out of bounds.')
            symbol = symbols[index]
            name = site['Symbol']['Name']
            if (offset in actual or name != symbol['Name']['Name'] or
                    symbol['Section']['Value'] != 0 or symbol['Binding']['Value'] != 1):
                raise ValueError('Relocations must identify distinct sites and undefined global symbols.')
            actual[offset] = (site['Type']['Value'], name, site['Addend'])
    return actual


def branch_or_address(kind, place, target):
    if kind in (282, 283):
        delta = target - place
        if delta % 4 or not -(1 << 27) <= delta < 1 << 27:
            raise ValueError('Branch relocation is unaligned or out of range.')
        opcode = 0x94000000 if kind == 283 else 0x14000000
        return 0xFC000000, opcode, 0x03FFFFFF, (delta // 4) & 0x03FFFFFF
    page_relative = kind in ADDRESS_TYPES
    delta = (target >> 12) - (place >> 12) if page_relative else target - place
    if not -(1 << 20) <= delta < 1 << 20:
        raise ValueError('Address relocation is out of range.')
    bits = ((delta & 3) << 29) | (((delta >> 2) & 0x7FFFF) << 5)
    return 0x9F000000, 0x90000000 if page_relative else 0x10000000, 0x60FFFFE0, bits


def relocate(word, kind, place, target):
    if kind == 277:
        mask, opcode, field, bits = 0x7FC00000, 0x11000000, 0x003FFC00, (target & 0xFFF) << 10
    elif kind in (286, 312):
        if target % 8:
            raise ValueError('64-bit load relocation is unaligned.')
        mask, opcode = (0xFF800000, 0xF9000000) if kind == 286 else (0xFFC00000, 0xF9400000)
        field, bits = 0x003FFC00, ((target & 0xFFF) // 8) << 10
    else:
        mask, opcode, field, bits = branch_or_address(kind, place, target)
    if word & mask != opcode or word & field:
        raise ValueError('Unexpected instruction or nonzero placeholder at a relocation site.')
    return word | bits


def resolve(code, entry, actual):
    sites = {site['offset']: site for site in entry['relocations']}
    expected = {offset: (KINDS[site['kind']], site['symbol'], site['addend']) for offset, site in sites.items()}
    if actual != expected:
        changed = sorted(offset for offset in actual.keys() | expected.keys()
                         if actual.get(offset) != expected.get(offset))
        locations = ', '.join(f'+{offset:#x}' for offset in changed[:8])
        raise ValueError(f'Relocation sites, symbols, types, or addends differ at {locations}.')
    output = bytearray(code)
    for offset, site in sites.items():
        if offset + 4 > len(output):
            raise ValueError('Relocation site lies outside the compiled function.')
        instruction, = unpack_from('<I', output, offset)
        target = site['target_address'] + site['addend']
        pack_into('<I', output, offset, relocate(instruction, expected[offset][0],
                                                entry['virtual_address'] + offset, target))
    return bytes(output)
