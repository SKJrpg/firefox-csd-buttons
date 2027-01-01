# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared paths. The executable never takes a system prefix from the environment."""

import os
import tempfile
from pathlib import Path

NAME = 'kos-caption-buttons'
SHORT_NAME = 'kos-cb'
ROOTS = ('usr/lib', 'usr/lib64', 'opt')


class Paths:
    def __init__(self, root=Path('/'), source=Path(__file__).resolve().parents[1]):
        self.root = root
        self.source = source
        self.roots = tuple(root / item for item in ROOTS)
        self.binary = root / 'usr/local/bin' / NAME
        self.shortcut = self.binary.with_name(SHORT_NAME)
        self.home = root / 'usr/local/lib' / NAME
        self.plugins = self.home / 'plugins'
        self.optional = self.home / 'optional'
        self.record = self.home / 'install.json'
        self.pending = root / 'run' / NAME / 'apt-packages'

    @property
    def installed(self):
        return self.source == self.home


class Mismatch(Exception):
    """The archive or its theme failed validation."""


def atomic_write(path, data, mode=0o644, owner=None):
    """Write beside the destination, never through an existing temporary link."""
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = tempfile.NamedTemporaryFile(dir=path.parent, prefix='.kos-', delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            stream.write(data)
            if owner is not None:
                os.fchown(stream.fileno(), *owner)
            os.fchmod(stream.fileno(), mode)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
