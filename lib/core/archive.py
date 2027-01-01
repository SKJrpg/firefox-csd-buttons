# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import zlib

from ..common import Mismatch


def parse_cd(buf):
    entries, pos = [], 0
    while pos < len(buf):
        if len(buf) - pos < 46:
            raise Mismatch(f'truncated central directory header at {pos}')
        if buf[pos:pos + 4] != b'PK\x01\x02':
            raise Mismatch(f'central directory broke at {pos}')
        fields = struct.unpack_from('<HHHHHHIIIHHHHHII', buf, pos + 4)
        nlen, elen, clen = fields[9], fields[10], fields[11]
        end = pos + 46 + nlen + elen + clen
        if not nlen or end > len(buf):
            raise Mismatch(f'invalid central directory entry length at {pos}')
        if fields[12]:
            raise Mismatch('split archives are not supported')
        if 0xFFFFFFFF in (fields[7], fields[8], fields[15]):
            raise Mismatch('zip64 archives are not supported')
        entries.append(dict(
            pos=pos, flag=fields[2], method=fields[3], crc=fields[6],
            csize=fields[7], usize=fields[8],
            local=fields[15], name=bytes(buf[pos + 46:pos + 46 + nlen]),
        ))
        pos = end
    return entries


def open_archive(src):
    eocd_at = len(src) - 22
    if eocd_at < 0 or src[eocd_at:eocd_at + 4] != b'PK\x05\x06':
        raise Mismatch('not an omni.ja with a trailing end record')
    sig, disk, cd_disk, disk_entries, count, cd_size, cd_off, comment = struct.unpack_from(
        '<IHHHHIIH', src, eocd_at)
    if (sig, comment, disk, cd_disk) != (0x06054b50, 0, 0, 0):
        raise Mismatch('unsupported archive header')
    if count == 0xFFFF or cd_size == 0xFFFFFFFF or cd_off == 0xFFFFFFFF:
        raise Mismatch('zip64 archives are not supported')
    if disk_entries != count:
        raise Mismatch('split archives are not supported')
    cd_end = cd_off + cd_size
    if cd_end > eocd_at:
        raise Mismatch('central directory extends past the trailing end record')
    if cd_off == 4 and src[4:8] == b'PK\x01\x02':
        if src[cd_end:cd_end + 4] != b'PK\x05\x06':
            raise Mismatch('missing the leading end record')
        cursor = cd_end + 22
        if cursor > eocd_at or src[cd_end:cursor] != src[eocd_at:]:
            raise Mismatch('optimized archive end records differ')
        # Mozilla's JarWriter writes the byte length from offset zero through
        # the preloaded data. It need not fall on an entry boundary: the
        # official Firefox and Zen archives cut through an entry.
        data_end = eocd_at
        preload, = struct.unpack_from('<I', src)
        if preload > data_end:
            raise Mismatch(f'preload boundary {preload} is beyond local file data')
    elif src[:4] == b'PK\x03\x04' and src[cd_off:cd_off + 4] == b'PK\x01\x02':
        if cd_end != eocd_at:
            raise Mismatch('standard ZIP central directory does not end at the end record')
        preload = None
        cursor = 0
        data_end = cd_off
    else:
        raise Mismatch('unrecognized omni.ja layout')
    cd = bytearray(src[cd_off:cd_end])
    entries = parse_cd(cd)
    if len(entries) != count:
        raise Mismatch('central directory count does not match')
    for entry in sorted(entries, key=lambda item: item['local']):
        if entry['flag'] & 0x8:
            raise Mismatch('zip data descriptors are not supported')
        if entry['local'] != cursor:
            raise Mismatch('archive entries are not contiguous')
        if cursor + 30 > data_end or src[cursor:cursor + 4] != b'PK\x03\x04':
            raise Mismatch(f'invalid local header at {cursor}')
        flag, method, _, _, crc, csize, usize, nlen, elen = struct.unpack_from(
            '<HHHHIIIHH', src, cursor + 6)
        name_at = cursor + 30
        entry['data'] = name_at + nlen + elen
        cursor = entry['data'] + csize
        if cursor > data_end:
            raise Mismatch('archive entry extends past the end of local file data')
        if (flag, method, crc, csize, usize, src[name_at:name_at + nlen]) != (
                entry['flag'], entry['method'], entry['crc'], entry['csize'],
                entry['usize'], entry['name']):
            raise Mismatch(f"local header disagrees with central directory for {entry['name']!r}")
    if cursor != data_end:
        raise Mismatch('archive data does not end where expected')
    return cd, entries, cd_off, preload


def css_bytes(src, entry):
    start = entry['data']
    return src[start:start + entry['csize']]


def deflate(data):
    compressor = zlib.compressobj(9, zlib.DEFLATED, -15)
    return compressor.compress(data) + compressor.flush()


def rebuild(src, cd, entries, target, payload, crc, usize, cd_off, preload):
    delta = len(payload) - target['csize']
    data_end = cd_off if preload is None else len(src) - 22
    if data_end + delta >= 0xFFFFFFFF:
        raise Mismatch('rebuilt archive requires zip64')
    struct.pack_into('<III', cd, target['pos'] + 16, crc, len(payload), usize)
    for entry in entries:
        if entry['local'] > target['local']:
            struct.pack_into('<I', cd, entry['pos'] + 42, entry['local'] + delta)
    data_at = target['data']
    header = bytearray(src[target['local']:data_at])
    struct.pack_into('<III', header, 14, crc, len(payload), usize)
    view = memoryview(src)
    eocd = bytearray(src[-22:])
    if preload is not None:
        cd_end = cd_off + len(cd)
        # The boundary is exclusive, so a target that ends there is preloaded.
        boundary = preload + delta if target['local'] < preload else preload
        return b''.join((
            struct.pack('<I', boundary), cd, view[cd_end:cd_end + 22],
            view[cd_end + 22:target['local']], header, payload,
            view[data_at + target['csize']:data_end], eocd,
        ))
    struct.pack_into('<I', eocd, 16, cd_off + delta)
    return b''.join((
        view[:target['local']], header, payload,
        view[data_at + target['csize']:data_end], cd, eocd,
    ))


def verify(out, expected, expected_cd, old_entries, old_preload, name):
    cd, entries, _, preload = open_archive(out)
    if cd != expected_cd or (preload is None) != (old_preload is None):
        raise Mismatch('rebuilt archive layout or central directory differs')
    if preload is not None:
        # Compare central directory positions, which identify entries even if
        # two entries have the same name.
        before = [entry['pos'] for entry in old_entries if entry['local'] < old_preload]
        after = [entry['pos'] for entry in entries if entry['local'] < preload]
        if before != after:
            raise Mismatch('rebuilt preload boundary covers different entries')
    target = next((entry for entry in entries if entry['name'] == name), None)
    if target is None:
        raise Mismatch('rebuilt archive has no caption stylesheet')
    data = css_bytes(out, target)
    if target['method'] == 8:
        try:
            raw = zlib.decompress(data, -15)
        except zlib.error:
            raise Mismatch('rebuilt caption stylesheet has an invalid deflate stream')
    else:
        raw = data
    if raw != expected:
        raise Mismatch('rebuilt caption stylesheet differs from the theme')
    if target['crc'] != zlib.crc32(raw):
        raise Mismatch('rebuilt caption stylesheet CRC is wrong')
    if target['method'] not in (0, 8) or target['csize'] != len(data) or target['usize'] != len(raw):
        raise Mismatch('rebuilt caption stylesheet method or size is wrong')


def stylesheet_text(src, target):
    label = target['name'].decode()
    if target['method'] not in (0, 8):
        raise Mismatch(f'{label} uses unsupported compression')
    if target['flag'] & 1:
        raise Mismatch(f'encrypted caption stylesheet {label}')
    data = css_bytes(src, target)
    if target['method'] == 8:
        try:
            raw = zlib.decompress(data, -15)
        except zlib.error:
            raise Mismatch(f'invalid deflate stream in {label}')
    else:
        raw = data
    if target['usize'] != len(raw):
        raise Mismatch(f'{label} size is wrong')
    if target['crc'] != zlib.crc32(raw):
        raise Mismatch(f'{label} CRC is wrong')
    return raw.decode('utf-8')
