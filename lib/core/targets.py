# SPDX-License-Identifier: GPL-3.0-or-later
import fcntl
import os
import select
import sys
from pathlib import Path

from ..plugins import Registry
from .cache import iter_homes
from .patch import apply


def stdin_tokens():
    # Manual callers may leave a pipe open. Hook commands read stdin to EOF.
    try:
        ready, _, _ = select.select([sys.stdin], [], [], 0)
    except (OSError, ValueError):
        return []
    if not ready:
        return []
    fd = sys.stdin.fileno()
    flags = fcntl.fcntl(fd, fcntl.F_GETFL)
    fcntl.fcntl(fd, fcntl.F_SETFL, flags | os.O_NONBLOCK)
    data = bytearray()
    try:
        while True:
            try:
                chunk = os.read(fd, 65536)
            except BlockingIOError:
                break
            if not chunk:
                break
            data += chunk
    finally:
        fcntl.fcntl(fd, fcntl.F_SETFL, flags)
    return [line.strip() for line in data.decode('utf-8', 'replace').splitlines() if line.strip()]


def selected(tokens, registry, backend=None):
    if not tokens:
        return registry.discover(iter_homes(registry.paths.root))
    jars = []
    for token in tokens:
        candidate = Path(token)
        rooted = Path('/') / token
        if candidate.is_file():
            jars.append(candidate)
        elif rooted.is_file() or '/' in token or token.endswith('.ja'):
            jars.append(rooted)
        else:
            from ..hooks.manager import package_database
            from ..packages import files
            database = package_database(registry.paths, backend)
            try:
                matches = [jar for jar in files(database, [token]) if registry.wants(jar)]
            except (OSError, ValueError, RuntimeError) as exc:
                print(f'ignore {token}: {exc}', file=sys.stderr)
                continue
            if not matches:
                print(f'ignore {token}', file=sys.stderr)
            jars.extend(matches)
    return jars


def patch_all(paths, tokens, backend=None, system_only=False):
    registry = Registry(paths, system_only=system_only)
    targets = selected(tokens, registry, backend)
    if not targets:
        print('no Firefox browser archives found', file=sys.stderr)
        return 1
    return apply(targets, registry)
