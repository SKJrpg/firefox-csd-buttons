# SPDX-License-Identifier: GPL-3.0-or-later
"""Optional Thunderbird and Betterbird caption buttons.

Off by default. Enable with `sudo kos-caption-buttons enable thunderbird`
or install with `sudo python3 kos-caption-buttons install --thunderbird`.
"""

ID = 'thunderbird'

SHEETS = (
    {
        'name': b'chrome/classic/skin/classic/messenger/messenger.css',
        'document': 'chrome://messenger/content/messenger.xhtml',
        'root': '#messengerWindow',
        'anchor': '.inline-toolbar,',
    },
)

CACHE_DIRS = {
    'thunderbird': ('thunderbird',),
    'thunderbird-bin': ('thunderbird',),
    'betterbird': ('betterbird',),
    'betterbird-bin': ('betterbird',),
}

_MAIL = {'thunderbird', 'thunderbird-bin', 'betterbird', 'betterbird-bin'}


def wants(path):
    return path.name == 'omni.ja' and path.parent.name.lower() in _MAIL


def discover(roots, homes):
    found = []
    for root in roots:
        if not root.is_dir():
            continue
        for name in sorted(_MAIL):
            jar = root / name / 'omni.ja'
            if jar.is_file() and wants(jar):
                found.append(jar)
    return found
