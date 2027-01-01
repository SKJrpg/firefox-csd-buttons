# SPDX-License-Identifier: GPL-3.0-or-later
from . import COMMAND, RPM_FILTERS
from ..packages.rpm import files


def render():
    return ''.join(f'{pattern}:in:{COMMAND} dnf4 ${{name}}\n' for pattern in RPM_FILTERS)


def targets(paths, stream, args):
    return files(args)
