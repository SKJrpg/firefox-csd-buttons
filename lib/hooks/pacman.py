# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

from . import COMMAND, PATTERNS


def render():
    targets = '\n'.join(f'Target = {item[1:]}' for item in PATTERNS)
    return f"""[Trigger]
Operation = Install
Operation = Upgrade
Type = Path
{targets}

[Action]
Description = Reapplying Firefox caption buttons...
When = PostTransaction
Exec = {COMMAND} pacman
NeedsTargets
"""


def targets(paths, stream, args):
    if args:
        raise ValueError('pacman expects paths on stdin')
    # NeedsTargets closes the pipe when all paths have been sent.
    return (Path('/') / line.rstrip('\n') for line in stream if line.strip())
