# SPDX-License-Identifier: GPL-3.0-or-later
"""Non-interactive transaction entry. Empty events must never fall back to discovery."""

import sys
from contextlib import redirect_stdout

from ..plugins import Registry
from ..state import read_record
from .manager import adapter


def eligible(paths, candidates, registry):
    seen = set()
    for item in candidates:
        if not item.is_absolute() or '..' in item.parts or item.name != 'omni.ja':
            continue
        path = paths.root / item.relative_to('/')
        if not any(path.is_relative_to(root) for root in paths.roots):
            continue
        if path in seen or path.is_symlink() or not path.is_file():
            continue
        # Reject a symlinked parent leading outside the system application roots.
        real = path.resolve()
        if not any(real.is_relative_to(root) for root in paths.roots):
            continue
        if registry.wants(path):
            seen.add(path)
            yield path


def run(paths, args, stream):
    # Standard output is a command channel for the DNF5 actions plugin.
    with redirect_stdout(sys.stderr):
        if not args:
            raise ValueError('missing hook backend')
        event, *params = args
        backend = 'apt' if event == 'apt-pre' else event
        if backend != read_record(paths).get('hookBackend'):
            raise ValueError(f'inactive hook: {event}')
        module = adapter(backend)
        if event == 'apt-pre':
            module.prepare(paths, stream)
            return 0
        registry = Registry(paths, system_only=True)
        targets = list(eligible(paths, module.targets(paths, stream, params), registry))
        if not targets:
            return 0
        from ..core.patch import apply
        return apply(targets, registry)
