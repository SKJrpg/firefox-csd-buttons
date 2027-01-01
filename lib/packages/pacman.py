# SPDX-License-Identifier: GPL-3.0-or-later
from . import query


def files(packages):
    return query(('pacman', '-Qlq'), packages)
