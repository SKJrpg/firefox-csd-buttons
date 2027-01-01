# SPDX-License-Identifier: GPL-3.0-or-later
"""Replace only managed files and undo completed changes if deployment fails."""

import os
import sys
from contextlib import ExitStack

from ..common import atomic_write
from ..state import current_hook, matches


def check_hook(paths, record, target=None):
    old = current_hook(paths, record)
    if old and (old.exists() or old.is_symlink()) and not matches(old, record.get('hookSha256')):
        raise RuntimeError(f'refusing to change modified hook: {old}')
    if target and target != old and (target.exists() or target.is_symlink()):
        raise RuntimeError(f'refusing to overwrite existing hook: {target}')
    return old


def managed_path(paths, name):
    path = paths.home / name
    if path.parent.resolve() != paths.home.resolve() / path.relative_to(paths.home).parent:
        raise RuntimeError(f'unexpected symlink in installation directory: {path}')
    return path


def commit(paths, changes, installing):
    """All validation precedes the first write. None means remove this file."""
    originals = {}
    for path in changes:
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise RuntimeError(f'expected a regular file: {path}')
        if path.exists():
            originals[path] = (path.read_bytes(), path.stat().st_mode & 0o777)
    with ExitStack() as undo:
        for path, data in changes.items():
            if data is None:
                if path not in originals:
                    continue
                path.unlink()
            else:
                mode = 0o755 if path == paths.binary else 0o644
                atomic_write(path, data, mode)
            if path in originals:
                undo.callback(atomic_write, path, *originals[path])
            else:
                undo.callback(path.unlink, missing_ok=True)
        if installing:
            try:
                paths.shortcut.symlink_to(paths.binary.name)
            except FileExistsError:
                if not is_shortcut(paths):
                    print(f'kept existing {paths.shortcut}, use {paths.binary} instead', file=sys.stderr)
        elif is_shortcut(paths):
            paths.shortcut.unlink()
        undo.pop_all()


def is_shortcut(paths):
    return paths.shortcut.is_symlink() and os.readlink(paths.shortcut) == paths.binary.name
