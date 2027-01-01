# SPDX-License-Identifier: GPL-3.0-or-later
"""Small, root-owned installation record shared by install, doctor and removal."""

import hashlib
import json
from pathlib import Path

from .hooks.manager import HOOKS, MODES

# Exact pacman hook from the single-file installer. Do not claim local edits.
LEGACY_PACMAN = '7895633156b4c5d8e77b5450af5041df6faa6ba52a3a278481008d63b476f1f6'

# Only adopt the bundled file versions from the two single-file releases.
LEGACY_PLUGINS = {
    'beyond_firefox.py': {'dcef446adfee56b2cbab50efccdae9af74ad5d20619cf5452453393377e59ddf'},
    'thunderbird.py': {
        '78182c7c506e36323aae545ff520241fb47e5925800c2b7cb1cf3a1813698cb0',
        '16dd29ed9c0e519e4861d0bb57f3cdcc61eddaa6ed937b754e99c9c872048f79',
    },
}
LEGACY_BINARIES = {
    'e74a521b7d01cd03679d2028580c8f950a6d6aa812deeeb59422f98d43de6bc9',
    '5f351550e232b4f242e1aae997e86c5e1b885f2668f21fb6b9e56ceefa9ab925',
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def matches(path, expected):
    return not path.is_symlink() and path.is_file() and digest(path.read_bytes()) == expected


def read_record(paths):
    if not paths.record.exists():
        legacy = paths.root / HOOKS['pacman']
        if matches(legacy, LEGACY_PACMAN):
            files = {}
            # The old installer had no manifest. Limit migration to known bundled copies.
            for key in ('plugins/beyond_firefox.py', 'optional/thunderbird.py', 'plugins/thunderbird.py'):
                path = paths.home / key
                if path.is_file() and not path.is_symlink():
                    checksum = digest(path.read_bytes())
                    if checksum in LEGACY_PLUGINS[path.name]:
                        files[key] = checksum
            binary = digest(paths.binary.read_bytes()) if paths.binary.is_file() else None
            if binary not in LEGACY_BINARIES:
                binary = None
            return dict(hookMode='auto', hookBackend='pacman', hookSha256=LEGACY_PACMAN,
                        files=files, binarySha256=binary)
        return {}
    if paths.record.is_symlink():
        raise ValueError(f'unexpected symlink: {paths.record}')
    data = json.loads(paths.record.read_text())
    if (not isinstance(data, dict) or data.get('hookMode') not in MODES
            or data.get('hookBackend') not in (*HOOKS, 'manual')
            or not isinstance(data.get('files'), dict)):
        raise ValueError(f'invalid installation record: {paths.record}')
    # A record can never authorize deletion outside the private Python tree.
    for name in data['files']:
        path = Path(name)
        if (path.suffix != '.py' or '..' in path.parts or path.parts[0] not in ('lib', 'plugins', 'optional')
                or str(path) != name):
            raise ValueError(f'invalid installed path: {name}')
    return data


def encode(record):
    return (json.dumps(record, indent=2, sort_keys=True) + '\n').encode()


def current_hook(paths, record):
    backend = record.get('hookBackend')
    return paths.root / HOOKS[backend] if backend in HOOKS else None
