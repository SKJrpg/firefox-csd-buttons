# SPDX-License-Identifier: GPL-3.0-or-later
from . import COMMAND, RPM_FILTERS
from ..packages.rpm import files


def render():
    return ''.join(
        f'post_transaction:{pattern}:in:enabled=host-only:{COMMAND} dnf5 ${{pkg.name}}\n'
        for pattern in RPM_FILTERS
    )


def targets(paths, stream, args):
    return files(args)
