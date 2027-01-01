# SPDX-License-Identifier: GPL-3.0-or-later
"""Recovery does not require the selected adapter or the archive writer."""

import sys

from ..privilege import require_root
from ..state import matches, read_record
from .files import check_hook, commit, managed_path


def uninstall(paths):
    require_root()
    record = read_record(paths)
    if not record:
        print('kos-cb is not installed')
        return 0
    hook = check_hook(paths, record)
    changes = {}
    if hook:
        changes[hook] = None
    for name, expected in record['files'].items():
        file = managed_path(paths, name)
        if matches(file, expected):
            changes[file] = None
        elif file.exists() or file.is_symlink():
            print(f'kept modified file: {file}', file=sys.stderr)
    if paths.binary.exists() and not matches(paths.binary, record.get('binarySha256')):
        raise RuntimeError(f'refusing to remove modified executable: {paths.binary}')
    changes.update({paths.pending: None, paths.binary: None, paths.record: None})
    commit(paths, changes, installing=False)
    directories = {path.parent for path in changes if path.is_relative_to(paths.home)}
    directories.add(paths.pending.parent)
    for directory in sorted(directories, key=lambda path: -len(path.parts)):
        try:
            directory.rmdir()
        except OSError:
            pass  # Nonempty directories may contain local plugins.
    print('Removed kos-cb. Existing patches remain until the next application upgrade.')
    return 0
