# SPDX-License-Identifier: GPL-3.0-or-later
"""Pair APT's v2 incoming-package list with the subsequent post-dpkg callback."""

from . import COMMAND
from ..common import atomic_write
from ..packages import PACKAGE_NAME
from ..packages.dpkg import files


def render():
    binary = COMMAND.split()[0]
    # A failing shell command aborts APT, including when the executable is gone.
    return f'''DPkg::Tools::Options::{binary}::Version "2";
DPkg::Pre-Install-Pkgs {{ "{COMMAND} apt-pre || true"; }};
DPkg::Post-Invoke {{ "{COMMAND} apt || true"; }};
'''


def prepare(paths, stream):
    # Drain the pipe even if the protocol is unexpected. Never persist APT's
    # configuration (which may contain credentials), only incoming package names.
    version = stream.readline().strip()
    actions = False
    names = {}
    for line in stream:
        if not actions:
            actions = not line.strip()
            continue
        parts = line.split(maxsplit=4)
        if len(parts) == 5 and parts[4].startswith('/') and PACKAGE_NAME.fullmatch(parts[0]):
            names[parts[0]] = None
    paths.pending.unlink(missing_ok=True)
    if version != 'VERSION 2':
        raise ValueError('expected APT hook protocol VERSION 2')
    if names:
        atomic_write(paths.pending, '\n'.join(names).encode(), 0o600)


def targets(paths, stream, args):
    if args:
        raise ValueError('APT reads its package list from the pre-install hook')
    if not paths.pending.is_file():
        return ()
    try:
        names = paths.pending.read_text().splitlines()
    finally:
        paths.pending.unlink(missing_ok=True)
    return files(names)
