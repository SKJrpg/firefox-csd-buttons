# SPDX-License-Identifier: GPL-3.0-or-later
"""Install the Python runtime, application plugins and at most one hook."""

from ..common import NAME
from ..core.targets import patch_all
from ..hooks.manager import HOOKS, adapter, parse_mode, select
from ..plugins import optional_source
from ..privilege import require_root
from ..state import digest, encode, matches, read_record
from .files import check_hook, commit, managed_path


def parse_install(args):
    mode, args = parse_mode(args)
    plugins = {}
    targets = []
    for arg in args:
        if arg == '--thunderbird':
            plugins['thunderbird'] = True
        elif arg.startswith('--with-') and arg[7:]:
            plugins[arg[7:]] = True
        elif arg == '--without-thunderbird':
            plugins['thunderbird'] = False
        elif arg.startswith('-'):
            raise ValueError(f'unknown option: {arg}')
        else:
            targets.append(arg)
    return mode, plugins, targets


def update_plugin(paths, name, enable, changes, files):
    source = optional_source(paths, name)
    if source is None:
        raise ValueError(f'unknown optional plugin: {name}')
    key = f'plugins/{source.name}'
    dest = managed_path(paths, key)
    if dest.exists() and not matches(dest, files.get(key)) and dest.read_bytes() != source.read_bytes():
        raise RuntimeError(f'refusing to change unrelated plugin: {dest}')
    if enable:
        changes[dest] = source.read_bytes()
        files[key] = digest(changes[dest])
    else:
        changes[dest] = None
        files.pop(key, None)


def set_plugin(paths, name, enable):
    require_root()
    record = read_record(paths)
    if not record:
        raise RuntimeError('run install before managing plugins')
    changes = {}
    update_plugin(paths, name, enable, changes, record['files'])
    changes[paths.record] = encode(record)
    commit(paths, changes, installing=True)
    if enable:
        print(f'enabled {name}')
        return patch_all(paths, [], system_only=True)
    print(f'disabled {name}. Existing patches remain until the next application upgrade.')
    return 0


def bundled_files(paths):
    # Preserve the package structure. Do not execute unselected adapters during installation.
    if paths.installed:
        return
    for file in sorted((paths.source / 'lib').rglob('*.py')):
        yield file.relative_to(paths.source).as_posix(), file
    for group, source in (('plugins', 'plugins'), ('optional', 'plugins/optional')):
        for file in sorted((paths.source / source).glob('*.py')):
            yield f'{group}/{file.name}', file


def install(paths, args):
    mode, options, targets = parse_install(args)
    require_root()
    previous = read_record(paths)
    choice = select(paths, mode or previous.get('hookMode', 'auto'))
    print(f'Hook: {choice.mode} -> {choice.backend} ({choice.reason})')
    if not choice.available:
        raise RuntimeError(f'{choice.mode} unavailable. Use --hook=manual to skip the hook.')

    hook = None
    hook_data = None
    if choice.backend in HOOKS:
        hook = paths.root / HOOKS[choice.backend]
        module = adapter(choice.backend)
        required = ['render', 'targets']
        if choice.backend == 'apt':
            required.append('prepare')
        if any(not callable(getattr(module, key, None)) for key in required):
            raise RuntimeError(f'incomplete hook adapter: {choice.backend}')
        hook_data = module.render().encode()
        if not hook_data:
            raise RuntimeError(f'empty hook: {choice.backend}')
    old = check_hook(paths, previous, hook)
    files = dict(previous.get('files', {}))
    changes = {}
    for key, source in bundled_files(paths):
        dest = managed_path(paths, key)
        data = source.read_bytes()
        if dest.exists() and not matches(dest, files.get(key)) and dest.read_bytes() != data:
            raise RuntimeError(f'refusing to overwrite modified file: {dest}')
        files[key] = digest(data)
        changes[dest] = data
        if key.startswith('optional/') and f'plugins/{source.name}' in files:
            options.setdefault(source.stem, True)
    for name, enabled in options.items():
        update_plugin(paths, name, enabled, changes, files)

    entry = paths.binary if paths.installed else paths.source / NAME
    changes[paths.binary] = entry.read_bytes()
    if (paths.binary.exists() and not matches(paths.binary, previous.get('binarySha256'))
            and paths.binary.read_bytes() != changes[paths.binary]):
        raise RuntimeError(f'refusing to overwrite modified executable: {paths.binary}')
    if old and old != hook:
        changes[old] = None
    if old == paths.root / HOOKS['apt']:
        changes[paths.pending] = None
    record = dict(hookMode=choice.mode, hookBackend=choice.backend, files=files,
                  hookSha256=digest(hook_data) if hook else None,
                  binarySha256=digest(changes[paths.binary]))
    changes[paths.record] = encode(record)
    if hook:
        changes[hook] = hook_data
    commit(paths, changes, installing=True)
    print(f'installed {paths.binary}')
    if hook:
        print(f'installed {hook}')
    return patch_all(paths, targets, choice.backend, system_only=True)
