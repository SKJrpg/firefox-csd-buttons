# firefox-csd-buttons

[简体中文](README.md) · **English**

Give Firefox and its forks NextKDE-style window buttons on Arch Linux and other distributions that use pacman. An optional plugin adds the same styling to Thunderbird and Betterbird.

[![Firefox with yellow, green and red window buttons in the upper-right corner of a new tab](docs/images/firefox-csd-buttons.png)](docs/images/firefox-csd-buttons.png)

In the screenshot, the buttons at the top right minimize the window (yellow), maximize or restore it (green), and close it (red). The application's own buttons keep their original behavior. `gtk-decoration-layout` controls their order and visibility.

Each dot is 14 px across with a 28 × 28 px click target. Symbols appear when you hover over the group or move keyboard focus into it. The dots turn gray when the window loses focus.

[Compatibility and test results](docs/compatibility.en.md) · [Plugin development](docs/plugins.en.md) · [Contributing](CONTRIBUTING.en.md)

## Installation

You need Python 3 and pacman. The script uses only the Python standard library. Check that the application draws its own title bar using client-side decorations (CSD), then close it before installing.

> [!IMPORTANT]
> The tool rewrites the application's `omni.ja` archive and clears the associated startup cache after writing. Patching a system installation affects all users. After you uninstall the tool, the styling stays in place until the next application upgrade or reinstall. You can [try it on a copy of the archive](CONTRIBUTING.en.md#try-it-on-a-copy-of-the-archive) first.

```sh
git clone https://github.com/SKJrpg/firefox-csd-buttons.git
cd firefox-csd-buttons
sudo ./kos-cb install
```

After installation, `kos-cb` and the original `kos-caption-buttons` command run the same script. To add the short command to an existing installation, update your checkout and run `sudo ./kos-cb install` again. If another program already uses `/usr/local/bin/kos-cb`, the installer leaves it in place and tells you to use the original command.

The installer sets up the [plugins](docs/plugins.en.md), writes `/etc/pacman.d/hooks/zz-kos-caption-buttons.hook` and immediately scans for installed applications to patch. Restart the application to see the buttons. The hook reapplies the patch whenever pacman installs or upgrades a matching package.

| Target | Default behavior |
| --- | --- |
| Firefox, Developer Edition, ESR, LibreWolf, Floorp, Zen, Waterfox, Mullvad Browser, GNU IceCat, FireDragon | Automatically looks for matching `browser/omni.ja` archives |
| Tor Browser | Detects copies installed by Tor Browser Launcher. Run the tool again after Tor Browser updates itself |
| Thunderbird, Betterbird | Disabled on first installation. Enable the optional plugin to include both |
| Flatpak, Snap, Wine Gecko, SeaMonkey | Unsupported |

See the [compatibility notes](docs/compatibility.en.md) for the versions tested and the scope of archive and desktop checks.

## Usage

To include Thunderbird and Betterbird, run the installer with the mail plugin enabled.

```sh
sudo ./kos-cb install --thunderbird
```

Once installed, you can run these commands from any directory.

| Task | Command |
| --- | --- |
| Show help | `kos-cb --help` |
| Rescan all enabled targets | `sudo kos-cb` |
| Patch a specific package | `sudo kos-cb firefox` |
| Enable the mail plugin and rescan | `sudo kos-cb enable thunderbird` |
| Stop applying patches to mail clients | `sudo kos-cb disable thunderbird` |
| Remove the script, hook and system plugins | `sudo kos-cb uninstall` |

To disable the mail plugin during reinstallation, use `install --without-thunderbird`. Disabling a plugin leaves existing patches in place. To restore the original appearance immediately, disable the relevant plugin or uninstall the tool, then reinstall the application from its original source. You can also uninstall the tool from the repository with `sudo ./kos-cb uninstall`.

### Tor Browser updates

Tor Browser replaces its archive when it updates itself. If you use Tor Browser Launcher, run the rescan command again. For a manually unpacked copy, pass the path to the archive directly if you have write access.

```sh
kos-cb ~/Applications/tor-browser/Browser/browser/omni.ja
```

### Understanding the output

- `patched` means the tool wrote the updated archive. If the theme already matches, the next run prints `skip` and leaves the file byte-for-byte identical.
- `skip …: no caption stylesheet` means the archive contains none of the stylesheets recognized by the enabled plugins. For mail clients, check that the mail plugin is enabled.
- `no Firefox browser archives found` means the scan found no target archives. If the installer already printed `installed`, the script and hook remain installed. Check the application paths and enabled plugins, then rescan.
- `failed` means the tool encountered an error. If the archive structure, CSS rules or historical theme fail validation, the tool preserves the original archive and continues checking the other targets. See [archive validation and migration](docs/compatibility.en.md#archive-validation-and-migration).

## Upstream and license

The button design comes from `shared/firefox/window-buttons.css` and `tools/integration/firefox_buttons.py` in [NextKde/NextKde](https://github.com/NextKde/NextKde/tree/324aabe0ce72e944955503a37b7c0b3297b84a97) at commit `324aabe0ce72e944955503a37b7c0b3297b84a97`.

NextKDE and this project are both licensed under [GPL-3.0-or-later](LICENSE).
