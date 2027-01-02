# SPDX-License-Identifier: Apache-2.0
"""Restricted transport for complete Practice grids, never general ZIP extraction."""
import hashlib
import stat
import struct
import zipfile

from library_server import grid, parse_metadata, require

MAX_ARCHIVE = 2**31 - 1
MAX_FILES = 120 * 16 * 2 + 5


def fingerprint(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def check_directory(path):
    """Bound central directory memory before ZipFile parses it. Classic ZIP only."""
    size = path.stat().st_size
    require(22 <= size <= MAX_ARCHIVE)
    with path.open('rb') as stream:
        stream.seek(-22, 2)
        signature, disk, start, count, total, length, offset, comment = struct.unpack(
            '<4s4H2IH', stream.read(22))
        require(signature == b'PK\x05\x06' and disk == start == comment == 0
                and 0 < count == total <= MAX_FILES and length <= count * 128
                and offset + length == size - 22)
        # Exclude ZIP64 locators that would override the bounded sizes above.
        require(size >= 42)
        stream.seek(-42, 2)
        require(stream.read(4) != b'PK\x06\x07')
    return count


def check_headers(path, members):
    """Require the packager's contiguous stored records, including local flags."""
    with path.open('rb') as stream:
        for member in members:
            require(member.header_offset == stream.tell())
            header = stream.read(30)
            require(len(header) == 30)
            sig, _, flags, method, _, _, crc, packed, size, length, extra = struct.unpack(
                '<4s5H3I2H', header)
            require(sig == b'PK\x03\x04' and flags == method == extra == 0
                    and crc == member.CRC and size == packed == member.file_size
                    and stream.read(length) == member.filename.encode('ascii'))
            stream.seek(size, 1)
        require(stream.tell() + sum(46 + len(m.filename) for m in members) + 22
                == path.stat().st_size)


def extract(path, target, song, remaining, progress):
    """Only create paths derived from the validated grid, in a fresh private directory."""
    count = check_directory(path)
    with zipfile.ZipFile(path) as archive:
        members = archive.infolist()
        names = {m.filename for m in members}
        require(count == len(members) == len(names) and 'manifest.json' in names)
        total = 0
        for m in members:
            limit = (65536 if m.filename.endswith('.json') else 1048576)
            if m.filename == 'audio-analysis.json':
                limit = 524288
            require(m.filename == m.orig_filename and not m.flag_bits and not m.extra
                    and not m.comment and m.compress_type == zipfile.ZIP_STORED
                    and 0 < m.file_size == m.compress_size <= limit
                    and stat.S_IFMT(m.external_attr >> 16) in (0, stat.S_IFREG)
                    and not m.external_attr & 0x410)
            total += m.file_size
        require(total <= remaining)
        check_headers(path, members)
        expected = list(grid(parse_metadata(archive.read('manifest.json'))))
        if 'analysis_sha256' in song:
            expected.append('audio-analysis.json')
        require(set(expected) == names)
        for i, name in enumerate(expected, 1):
            progress(f'Extracting {i}/{count}')
            dest = target/name
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open('xb') as output:
                output.write(archive.read(name))
