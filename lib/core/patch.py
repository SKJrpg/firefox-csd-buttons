# SPDX-License-Identifier: GPL-3.0-or-later
import sys
import zlib
from pathlib import Path

from ..common import Mismatch, atomic_write
from .archive import deflate, open_archive, rebuild, stylesheet_text, verify
from .cache import clear_cache
from .theme import SHEETS, rewrite


def patch(path, registry):
    path = Path(path)
    if not path.is_file():
        raise Mismatch(f'{path} is not a file')
    src = path.read_bytes()
    _, entries, _, _ = open_archive(src)
    present = []
    sheets = registry.sheets() or SHEETS
    for sheet in sheets:
        matches = [entry for entry in entries if entry['name'] == sheet.name]
        if len(matches) > 1:
            raise Mismatch(f'archive contains multiple {sheet.name.decode()} stylesheets')
        if matches:
            present.append(sheet)
    if not present:
        print(f'skip {path}: no caption stylesheet')
        return False
    changed = False
    for sheet in present:
        cd, entries, cd_off, preload = open_archive(src)
        target = next(entry for entry in entries if entry['name'] == sheet.name)
        rewritten = rewrite(stylesheet_text(src, target), sheet)
        if rewritten is None:
            continue
        new = rewritten.encode('utf-8')
        payload = deflate(new) if target['method'] == 8 else new
        src = rebuild(src, cd, entries, target, payload, zlib.crc32(new), len(new), cd_off, preload)
        verify(src, new, cd, entries, preload, sheet.name)
        changed = True
    if not changed:
        print(f'skip {path}')
        return False
    info = path.stat()
    atomic_write(path, src, info.st_mode & 0o777, (info.st_uid, info.st_gid))
    print(f'patched {path}')
    return True


def apply(targets, registry):
    failed = False
    for path in dict.fromkeys(targets):
        if not path.exists():
            print(f'missing {path}', file=sys.stderr)
            failed = True
            continue
        try:
            if patch(path, registry):
                clear_cache(path, registry)
        except (Mismatch, OSError, UnicodeError) as exc:
            print(f'failed {path}: {exc}', file=sys.stderr)
            failed = True
    return int(failed)
