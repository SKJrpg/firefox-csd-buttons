# Compatibility and test results

[简体中文](compatibility.md) · **English**

[Back to the README](../README.en.md) · [Plugin development](plugins.en.md) · [Testing](../CONTRIBUTING.en.md)

## Target paths

After a package installation or upgrade, the pacman hook passes matching paths to the script on standard input. In the table, `<root>` stands for either `/usr/lib` or `/opt`.

| Target | Matching paths | Stylesheet in the archive |
| --- | --- | --- |
| Firefox-based browsers | `<root>/<app>/browser/omni.ja` or `<root>/<app>/Browser/browser/omni.ja` | `chrome/browser/skin/classic/browser/browser.css` |
| Thunderbird and Betterbird | `<root>/<app>/omni.ja` where the application directory is `thunderbird`, `betterbird` or either name with a `-bin` suffix | `chrome/classic/skin/classic/messenger/messenger.css`, requires the `thunderbird` plugin |

Installation and scans without arguments also check `~/.local/share/torbrowser/tbb/*/tor-browser/Browser/browser/omni.ja` for Tor Browser Launcher installations. Tor Browser's own updater bypasses the pacman hook.

Wine Gecko, Flatpak and Snap are unsupported. SeaMonkey 2.53 uses `#window-controls` in `navigator.css` and separate window controls. It lacks the Firefox title bar rules the patch needs.

## Archive validation and migration

The tool handles standard ZIP and Mozilla-optimized archives with stored or DEFLATE-compressed stylesheets. Before writing, it checks the archive layout, the length and CRC of the target stylesheet, then parses the rebuilt archive again. It skips archives that lack a target stylesheet. If a target appears more than once, the button rules differ or the CSS insertion point is missing, the tool reports the problem and preserves the original file.

- **First run** replaces the four button icon rules and inserts the theme block. The rest of the CSS stays intact.
- **Subsequent runs** leave the file byte-for-byte identical when the current theme matches exactly.
- **Migration** recognizes the complete `kos-omni-trial` patch and the NextKDE theme from commit `31665fc`. It rejects manually edited or unknown themes and missing, duplicated or reversed theme markers.

The first four bytes of a Mozilla-optimized archive specify the preload length measured from the beginning of the file. The boundary can fall inside an entry, as seen in Firefox and Zen. If the stylesheet entry starts within the preloaded region, the tool adjusts the boundary by the change in compressed size and verifies that the same entries remain covered. See [Mozilla's JarWriter implementation](https://raw.githubusercontent.com/mozilla-firefox/firefox/main/python/mozbuild/mozpack/mozjar.py) for the format.

## Tested archives

These [previous test results](https://github.com/SKJrpg/firefox-csd-buttons/blob/cc4795a0f1a194eb26723c7b09deaa37496971ee/README.md) cover copies of the archives from the versions listed below. Archive tests verify that the tool rewrites files correctly. Desktop behavior is checked separately.

| Application and version | Layout or installation path | Results |
| --- | --- | --- |
| Firefox 161.0.1-1.1 and Zen Browser 1.25.1b-1 | Mozilla-optimized | First and repeat runs, migration and simulated upgrades passed. The preloaded entry set and the raw data of other entries stayed intact. The tool rejected invalid preload boundaries |
| Floorp 12.21.4-1 | Standard ZIP | First and repeat runs, migration and simulated upgrades passed. Other entries retained their original raw data |
| CachyOS LibreWolf 161.0.1, firefox-pure 160.0 and firefox-esr-bin 153.8 | `/usr/lib/librewolf`, `/usr/lib/firefox` and `/opt/firefox-esr`, respectively | Package copies passed first and repeat runs, CRC checks and layout validation |
| Waterfox 6.7.10, Mullvad Browser 16.0.4 and Firefox Developer Edition 163.0b3 | `/opt/waterfox`, `/opt/mullvad-browser` and `/usr/lib/firefox-developer-edition`, respectively | Package copies passed first and repeat runs |
| Tor Browser 153.7.0 | Standard ZIP with DEFLATE-compressed `browser.css` | First and repeat runs passed. The compression method stayed the same |
| Thunderbird 161.0-1.1 and Betterbird 153.8.0esr-1 | Standard ZIP in `/usr/lib/thunderbird` and `/opt/betterbird` | With the plugin enabled, both temporary copies passed first and repeat runs. Other entries retained their original raw data |

Mullvad Browser's launcher sets `HOME` to `~/.mullvad-browser`. The official Tor Browser bundle puts its startup cache in `.cache` beside the launcher script. The tool checks both locations.

GNU IceCat and FireDragon use the same archive path pattern. No package test results are available for those browsers yet.

## Desktop behavior

Earlier checks with a copy of Firefox 161 in an isolated Xvfb session confirmed the following behavior.

- The yellow, green and red dots appeared in the expected positions with 28 px spacing.
- Moving the pointer into the button group revealed all three symbols. Moving it away hid them again.
- Clicking 10 px outside the visible close dot still closed the window.

On KDE, three behaviors still need testing. Check whether the buttons turn gray when the window loses focus, the green button switches between maximize and restore symbols, and dragging an empty area of the title bar moves the window. Other browsers also need desktop testing even where their archives passed validation.
