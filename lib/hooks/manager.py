# SPDX-License-Identifier: GPL-3.0-or-later
"""Select one hook from host identity and available tools, without importing adapters."""

import configparser
import shutil
from dataclasses import dataclass
from pathlib import Path

from ..common import NAME

HOOKS = {
    'pacman': f'etc/pacman.d/hooks/zz-{NAME}.hook',
    'apt': f'etc/apt/apt.conf.d/99-{NAME}',
    'dnf4': f'etc/dnf/plugins/post-transaction-actions.d/{NAME}.action',
    'dnf5': f'etc/dnf/libdnf5-plugins/actions.d/{NAME}.actions',
}
MODES = ('auto', 'manual', *HOOKS)
DATABASES = {'pacman': 'pacman', 'apt': 'dpkg', 'dnf4': 'rpm', 'dnf5': 'rpm'}
FAMILIES = {
    'pacman': ('arch', 'cachyos', 'manjaro', 'endeavouros', 'garuda', 'artix', 'arcolinux'),
    'apt': ('debian', 'ubuntu', 'linuxmint', 'pop'),
    'dnf': ('fedora', 'rhel', 'centos', 'rocky', 'almalinux', 'ol'),
}


@dataclass(frozen=True)
class Choice:
    mode: str
    backend: str
    reason: str

    @property
    def available(self):
        return self.mode == 'auto' or self.mode == self.backend


def host_id(paths):
    release = paths.root / 'etc/os-release'
    if not release.exists():
        release = paths.root / 'usr/lib/os-release'
    if release.is_file():
        for line in release.read_text().splitlines():
            key, _, value = line.partition('=')
            if key == 'ID':
                return value.strip().strip('"\'').lower()
    return 'unknown'


def family(paths):
    name = host_id(paths)
    return next((key for key, ids in FAMILIES.items() if name in ids), None)


def package_database(paths, backend=None):
    # An explicit package argument is useful even if the DNF plugin is missing.
    if backend is None:
        from ..state import read_record
        backend = read_record(paths).get('hookBackend')
    if backend in DATABASES:
        return DATABASES[backend]
    return {'pacman': 'pacman', 'apt': 'dpkg', 'dnf': 'rpm'}.get(family(paths))


def dnf_default():
    binary = shutil.which('dnf')
    if not binary:
        return 'dnf5' if shutil.which('dnf5') else 'dnf4'
    target = Path(binary).resolve()
    dnf5 = shutil.which('dnf5')
    if target.name == 'dnf5' or (dnf5 and target == Path(dnf5).resolve()):
        return 'dnf5'
    return 'dnf4'


def dnf_problem(paths, backend):
    if not shutil.which(backend) and not (shutil.which('dnf') and dnf_default() == backend):
        return f'missing {backend}'
    if backend == 'dnf5':
        package = 'libdnf5-plugin-actions'
        config = paths.root / 'etc/dnf/libdnf5-plugins/actions.conf'
        patterns = ('usr/lib*/libdnf5/plugins/actions.so', 'usr/lib/*/libdnf5/plugins/actions.so')
    else:
        package = 'python3-dnf-plugin-post-transaction-actions'
        config = paths.root / 'etc/dnf/plugins/post-transaction-actions.conf'
        patterns = ('usr/lib*/python*/*-packages/dnf-plugins/post-transaction-actions.py',)
    if not any(file.is_file() for pattern in patterns for file in paths.root.glob(pattern)):
        return f'missing {package}'
    try:
        for file, option in ((paths.root / 'etc/dnf/dnf.conf', 'plugins'), (config, 'enabled')):
            if not file.exists():
                continue
            parser = configparser.ConfigParser(interpolation=None, strict=False)
            parser.read_string(file.read_text())
            if not parser.getboolean('main', option, fallback=True):
                return f'{option} disabled in {file}'
            if file == config and backend == 'dnf4':
                override = parser.get('main', 'actiondir', fallback='')
                if override and Path(override) != Path('/etc/dnf/plugins/post-transaction-actions.d'):
                    return f'custom actiondir in {file}'
    except (configparser.Error, ValueError, OSError) as exc:
        return f'cannot check {file}: {exc}'
    return ''


def select(paths, mode):
    if mode not in MODES:
        raise ValueError(f'unknown hook mode: {mode}')
    if mode == 'manual':
        return Choice(mode, 'manual', 'disabled by request')
    backend = family(paths) if mode == 'auto' else mode
    if backend is None:
        return Choice(mode, 'manual', f'no automatic hook for {host_id(paths)}')
    if backend == 'dnf':
        backend = dnf_default()
    tools = {'apt': ('apt-get', 'dpkg-query'), 'pacman': ('pacman',)}.get(backend, ('rpm',))
    for tool in tools:
        if not shutil.which(tool):
            return Choice(mode, 'manual', f'missing {tool}')
    if backend.startswith('dnf'):
        problem = dnf_problem(paths, backend)
        if problem:
            return Choice(mode, 'manual', problem)
    return Choice(mode, backend, 'tools detected')


def adapter(backend):
    # Never interpolate an OS identifier, a record or an argument into an import.
    if backend == 'pacman':
        from . import pacman as module
    elif backend == 'apt':
        from . import apt as module
    elif backend == 'dnf4':
        from . import dnf4 as module
    elif backend == 'dnf5':
        from . import dnf5 as module
    else:
        raise ValueError(f'unknown hook adapter: {backend}')
    return module


def parse_mode(args):
    selected = None
    remaining = []
    for arg in args:
        if arg.startswith('--hook=') or arg == '--no-hook':
            mode = 'manual' if arg == '--no-hook' else arg.partition('=')[2]
            if mode not in MODES or selected is not None:
                raise ValueError(f'invalid or repeated hook option: {arg}')
            selected = mode
        else:
            remaining.append(arg)
    return selected, remaining
