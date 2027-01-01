# SPDX-License-Identifier: GPL-3.0-or-later
import os


def require_root():
    if os.geteuid() != 0:
        raise PermissionError('需要 root 权限，请使用 sudo 重新运行此命令。')
