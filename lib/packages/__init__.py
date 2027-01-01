# SPDX-License-Identifier: GPL-3.0-or-later
"""Local package databases only. Never run a package transaction from a hook."""

import re
import subprocess
from pathlib import Path

PACKAGE_NAME = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9.+_:@~-]*')


def query(command, packages):
    names = list(dict.fromkeys(packages))
    if not all(PACKAGE_NAME.fullmatch(name) for name in names):
        raise ValueError('invalid package name')
    # Bound argument size and peak memory during a large APT dist-upgrade.
    for offset in range(0, len(names), 32):
        result = subprocess.run(
            [*command, '--', *names[offset:offset + 32]], capture_output=True,
            text=True, errors='replace', check=False,
        )
        if result.returncode and not result.stdout:
            raise RuntimeError(result.stderr.strip() or f'{command[0]} query failed')
        for line in result.stdout.splitlines():
            if line.startswith('/') and line.endswith('/omni.ja'):
                yield Path(line)


def files(database, packages):
    if database == 'pacman':
        from .pacman import files as lookup
    elif database == 'dpkg':
        from .dpkg import files as lookup
    elif database == 'rpm':
        from .rpm import files as lookup
    else:
        raise ValueError('no package database selected, pass an archive path instead')
    return lookup(packages)
