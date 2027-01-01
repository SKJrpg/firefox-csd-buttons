# SPDX-License-Identifier: GPL-3.0-or-later
from ..common import NAME, ROOTS

# Keep the long installed path stable for upgrades and local integrations.
COMMAND = f'/usr/local/bin/{NAME} hook'
PATTERNS = tuple(
    f'/{root}/{pattern}' for root in ROOTS
    for pattern in ('*/browser/omni.ja', '*/Browser/browser/omni.ja',
                    'thunderbird/omni.ja', 'thunderbird-bin/omni.ja',
                    'betterbird/omni.ja', 'betterbird-bin/omni.ja')
)
# File lists can be missing from RPM repository metadata.
RPM_FILTERS = ('firefox', 'firefox-esr', 'thunderbird', 'betterbird', 'librewolf', *PATTERNS)
