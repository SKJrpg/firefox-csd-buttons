# SPDX-License-Identifier: GPL-3.0-or-later
import importlib.util
import os
import sys
from functools import cached_property
from pathlib import Path


def app_dir(path):
    parent = path.parent
    if parent.name.lower() != 'browser':
        return parent
    if parent.parent.name == 'Browser':
        return parent.parent.parent
    return parent.parent


def load_plugin_file(path):
    spec = importlib.util.spec_from_file_location(f'kos_plugin_{path.stem}', path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'cannot load {path}')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not getattr(module, 'ID', ''):
        raise RuntimeError(f'{path} has no ID')
    return module


def load_plugins(directories):
    loaded = []
    seen = set()
    for directory in directories:
        for path in sorted(Path(directory).glob('*.py')):
            if path.name.startswith('_'):
                continue
            try:
                module = load_plugin_file(path)
            except Exception as exc:
                print(f'ignore plugin {path}: {exc}', file=sys.stderr)
                continue
            if module.ID in seen:
                print(f'ignore plugin {path}: {module.ID} is already loaded', file=sys.stderr)
                continue
            seen.add(module.ID)
            loaded.append(module)
    return loaded


class Registry:
    """One set of application plugins per command, independent of the package manager."""

    def __init__(self, paths, system_only=False):
        self.paths = paths
        self.system_only = system_only

    @cached_property
    def modules(self):
        directories = [self.paths.plugins]
        if not self.system_only:
            if not self.paths.installed:
                directories.insert(0, self.paths.source / 'plugins')
            if os.geteuid() != 0:
                data = os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share'
                directories.append(Path(data) / 'kos/caption-buttons/plugins')
        return load_plugins(directories)

    def sheets(self):
        from .core.theme import Sheet
        found = {}
        for module in self.modules:
            for item in getattr(module, 'SHEETS', ()):
                name = item['name']
                if name not in found:
                    found[name] = Sheet(name, item['document'], item['root'], item['anchor'])
        return list(found.values())

    def cache_dirs(self, name):
        return [item for module in self.modules
                for item in getattr(module, 'CACHE_DIRS', {}).get(name, ())]

    def portable_home(self, name):
        for module in self.modules:
            home = getattr(module, 'PORTABLE_HOMES', {}).get(name)
            if home:
                return home
        return None

    def wants(self, path):
        return path.name == 'omni.ja' and any(
            plugin.wants(path) for plugin in self.modules if hasattr(plugin, 'wants')
        )

    def discover(self, homes):
        return sorted({path for module in self.modules if hasattr(module, 'discover')
                       for path in module.discover(self.paths.roots, homes)})

    def tor_bundles(self, home):
        return [path for module in self.modules if hasattr(module, 'tor_bundles')
                for path in module.tor_bundles(home)]


def optional_source(paths, name):
    if not name or Path(name).name != name or name.startswith('.'):
        return None
    directories = [paths.optional]
    if not paths.installed:
        directories.insert(0, paths.source / 'plugins/optional')
    for directory in directories:
        for path in sorted(directory.glob('*.py')):
            if path.name.startswith('_'):
                continue
            if path.stem == name:
                return path
            try:
                if load_plugin_file(path).ID == name:
                    return path
            except Exception as exc:
                print(f'ignore plugin {path}: {exc}', file=sys.stderr)
    return None
