# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only inspection. No Python application plugins, installers or package queries."""

from ..hooks.manager import host_id, parse_mode, select
from ..state import current_hook, matches, read_record


def doctor(paths, args):
    mode, extra = parse_mode(args)
    if extra:
        raise ValueError(f'unexpected doctor argument: {extra[0]}')
    record = read_record(paths)
    choice = select(paths, mode or record.get('hookMode', 'auto'))
    print(f'System: {host_id(paths)}')
    print(f'Hook: {choice.mode} -> {choice.backend} ({choice.reason})')
    print(f'Installed hook: {record.get("hookBackend", "none")}')
    hook = current_hook(paths, record)
    failed = not choice.available
    if hook:
        intact = matches(hook, record.get('hookSha256'))
        print(f'Hook file: {hook} ({"ok" if intact else "missing or modified"})')
        failed |= not intact
    if record and record['hookBackend'] != choice.backend:
        print('Run install to apply the selected hook.')
    for root in paths.roots:
        print(f'Archive root: {root} ({"present" if root.is_dir() else "absent"})')
    for directory in dict.fromkeys((paths.source / 'plugins', paths.plugins)):
        files = sorted(p.name for p in directory.glob('*.py') if not p.name.startswith('_'))
        print(f'Plugin files in {directory}: {", ".join(files) or "none"}')
    return int(failed)
