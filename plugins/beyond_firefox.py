# SPDX-License-Identifier: GPL-3.0-or-later
"""Targets NextKde does not implement.

NK styles only the official Firefox profile, and only through userChrome.css.
It does not rewrite omni.ja, and it leaves every other browser on the overlay
path. This plugin owns those jars: Firefox forks and Tor Browser's unpacked
bundle. Thunderbird and Betterbird are an optional plugin.
"""

ID = 'beyond-firefox'

SHEETS = (
    {
        'name': b'chrome/browser/skin/classic/browser/browser.css',
        'document': 'chrome://browser/content/browser.xhtml',
        'root': '#main-window',
        'anchor': '.titlebar-return-to-opener {',
    },
)

# Install directory -> startup cache relative to the rewritten HOME's .cache.
CACHE_DIRS = {
    'firefox': ('mozilla/firefox',),
    'firefox-bin': ('mozilla/firefox',),
    'firefox-developer-edition': ('mozilla/firefox',),
    'firefox-nightly': ('mozilla/firefox',),
    'firefox-esr': ('mozilla/firefox',),
    'librewolf': ('librewolf', 'mozilla/librewolf'),
    'librewolf-bin': ('librewolf', 'mozilla/librewolf'),
    'floorp': ('floorp', 'ablaze/floorp'),
    'floorp-bin': ('floorp', 'ablaze/floorp'),
    'zen': ('zen', 'mozilla/zen'),
    'zen-browser': ('zen', 'mozilla/zen'),
    'zen-browser-bin': ('zen', 'mozilla/zen'),
    'waterfox': ('waterfox', 'browserworks/waterfox'),
    'waterfox-bin': ('waterfox', 'browserworks/waterfox'),
    'waterfox-current-bin': ('waterfox', 'browserworks/waterfox'),
    'firedragon': ('firedragon', 'garuda/firedragon'),
    'firedragon-bin': ('firedragon', 'garuda/firedragon'),
    'mullvad-browser': ('mullvad/mullvadbrowser', 'mullvad-browser', 'mullvad'),
    'mullvad-browser-bin': ('mullvad/mullvadbrowser', 'mullvad-browser', 'mullvad'),
    'tor-browser': ('torproject/tor-browser', 'tor-browser', 'torbrowser'),
    'tor-browser-bin': ('torproject/tor-browser', 'tor-browser', 'torbrowser'),
    'icecat': ('icecat', 'gnu/icecat', 'mozilla/icecat'),
}

# Packaged Mullvad sets HOME to this directory, so its cache is not ~/.cache.
PORTABLE_HOMES = {
    'mullvad-browser': '.mullvad-browser',
    'mullvad-browser-bin': '.mullvad-browser',
}

_NOT_BROWSER = {'thunderbird', 'betterbird'}


def _app_name(path):
    parent = path.parent
    if parent.name.lower() != 'browser':
        return parent.name.lower()
    if parent.parent.name == 'Browser':
        return parent.parent.parent.name.lower()
    return parent.parent.name.lower()


def wants(path):
    if path.name != 'omni.ja':
        return False
    parent = path.parent.name.lower()
    if parent == 'browser':
        return _app_name(path) not in _NOT_BROWSER
    return False


def tor_bundles(home):
    root = home / '.local' / 'share'
    if not root.is_dir():
        return []
    return [
        jar for jar in root.glob('torbrowser/tbb/*/tor-browser/Browser/browser/omni.ja')
        if jar.is_file() and wants(jar)
    ]


def discover(roots, homes):
    found = []
    for root in roots:
        if not root.is_dir():
            continue
        for pattern in ('*/browser/omni.ja', '*/Browser/browser/omni.ja'):
            for jar in root.glob(pattern):
                if jar.is_file() and wants(jar):
                    found.append(jar)
    for home in homes:
        found.extend(tor_bundles(home))
    return found
