# SPDX-License-Identifier: GPL-3.0-or-later
import shutil

from ..plugins import app_dir

PRIVATE_CACHE_GLOBS = ('*/*/startupCache', '*/*/*/startupCache')


def cache_patterns(path, registry):
    name = app_dir(path).name
    dirs = registry.cache_dirs(name)
    if not dirs:
        dirs = ['mozilla/firefox'] if name.startswith('firefox') else [name]
    return [f'{item}/*/startupCache' for item in dict.fromkeys(dirs)]


def iter_homes(root):
    homes = []
    home_root = root / 'home'
    if home_root.is_dir():
        homes.extend(item for item in home_root.iterdir() if item.is_dir() and not item.is_symlink())
    admin = root / 'root'
    if admin.is_dir() and not admin.is_symlink():
        homes.append(admin)
    return homes


def remove_startup_cache(cache, root, seen):
    if cache.is_symlink() or not cache.is_dir() or cache.name != 'startupCache':
        return False
    try:
        resolved = cache.resolve()
        resolved.relative_to(root.resolve())
    except ValueError:
        return False
    if resolved in seen:
        return False
    seen.add(resolved)
    shutil.rmtree(cache)
    print(f'removed {cache}')
    return True


def clear_private_cache(root, seen):
    if root.is_symlink() or not root.is_dir():
        return False
    removed = False
    for pattern in PRIVATE_CACHE_GLOBS:
        for cache in root.glob(pattern):
            removed = remove_startup_cache(cache, root, seen) or removed
    return removed


def clear_cache(path, registry, homes=None):
    if homes is None:
        homes = iter_homes(registry.paths.root)
    seen = set()
    removed = False
    if any(path.resolve().is_relative_to(root) for root in registry.paths.roots):
        for home in homes:
            cache_home = home / '.cache'
            if cache_home.is_symlink() or not cache_home.is_dir():
                continue
            for pattern in cache_patterns(path, registry):
                for cache in cache_home.glob(pattern):
                    removed = remove_startup_cache(cache, cache_home, seen) or removed
        portable = registry.portable_home(app_dir(path).name)
        if portable:
            for home in homes:
                if not (home / portable).is_symlink():
                    removed = clear_private_cache(home / portable / '.cache', seen) or removed
    # Tor and Mullvad tarballs set HOME to the directory that contains the
    # launcher, so the startup cache lives beside browser/ rather than in
    # the user's ~/.cache.
    removed = clear_private_cache(path.parent.parent / '.cache', seen) or removed
    return removed
