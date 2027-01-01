# firefox-csd-buttons

[简体中文](README.md) · **English**

Give Firefox and its forks NextKDE-style window buttons on Linux. `kos-cb` can reapply the theme after upgrades through pacman, APT, DNF4 or DNF5. An optional plugin adds the same styling to Thunderbird and Betterbird.

[![Firefox with yellow, green and red window buttons in the upper-right corner of a new tab](docs/images/firefox-csd-buttons.png)](docs/images/firefox-csd-buttons.png)

In the screenshot, the buttons at the top right minimize the window (yellow), maximize or restore it (green), and close it (red). The application's own buttons keep their original behavior. `gtk-decoration-layout` controls their order and visibility.

Each dot is 14 px across with a 28 × 28 px click target. Symbols appear when you hover over the group or move keyboard focus into it. The dots turn gray when the window loses focus.

[Compatibility and test results](docs/compatibility.en.md) · [Plugin development](docs/plugins.en.md) · [Contributing](CONTRIBUTING.en.md)

## Installation

You need Python 3.9 or later. The tool uses only the standard library. Keep the whole checkout because the launcher needs `lib/` and `plugins/`. Check that the application draws its own title bar using client-side decorations (CSD), then close it before installing.

> [!IMPORTANT]
> The tool rewrites the application's `omni.ja` archive and clears the associated startup cache after writing. Patching a system installation affects all users. After you uninstall the tool, the styling stays in place until the next application upgrade or reinstall. You can [try it on a copy of the archive](CONTRIBUTING.en.md#try-it-on-a-copy-of-the-archive) first.

```sh
git clone https://github.com/SKJrpg/firefox-csd-buttons.git
cd firefox-csd-buttons
./kos-cb doctor
sudo ./kos-cb install
```

After installation, `kos-cb` and the original `kos-caption-buttons` command run the same script. To add the short command to an existing installation, update your checkout and run `sudo ./kos-cb install` again. If another program already uses `/usr/local/bin/kos-cb`, the installer leaves it in place and tells you to use the original command.

The installer deploys the modules and [plugins](docs/plugins.en.md), registers at most one hook and scans for installed applications to patch. Restart the application to see the buttons.

### Reapplying patches after upgrades

`doctor` checks the host, available backend and installed hook without changing the system. The first install defaults to `--hook=auto`. On an unknown distribution, or if a required tool or enabled DNF plugin is missing, auto mode explains the problem and falls back to `manual`. Manual mode still scans on installation. Run `sudo kos-cb` to reapply the patch later.

| Package manager | Option | Required tools or plugins |
| --- | --- | --- |
| pacman on Arch Linux and selected derivatives | `--hook=pacman` | `pacman` |
| APT on Debian and Ubuntu | `--hook=apt` | `apt-get`, `dpkg-query`, native DEBs only |
| DNF4 | `--hook=dnf4` | `rpm`, `python3-dnf-plugin-post-transaction-actions` |
| DNF5 | `--hook=dnf5` | `rpm`, `libdnf5-plugin-actions` |

To switch backends, run a command such as `sudo ./kos-cb install --hook=apt` in the checkout. If the requested backend is unavailable, installation stops before writing files. Use `--hook=manual` or `--no-hook` to turn off automatic patching. Reinstalling remembers the previous choice. Use `--hook=auto` to detect the backend again. See [hook behavior and test results](docs/compatibility.en.md#package-hooks).

The APT hook cannot patch Ubuntu's default Firefox Snap. For native DEBs, use the actual package name, for example `sudo kos-cb firefox-esr`.

### Application support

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
| Check the backend and installation | `kos-cb doctor` |
| Rescan all enabled targets | `sudo kos-cb` |
| Patch a specific package | `sudo kos-cb firefox` |
| Enable the mail plugin and rescan | `sudo kos-cb enable thunderbird` |
| Stop applying patches to mail clients | `sudo kos-cb disable thunderbird` |
| Remove the commands, hook and managed modules and plugins | `sudo kos-cb uninstall` |

To disable the mail plugin during reinstallation, use `install --without-thunderbird`. Disabling a plugin leaves existing patches in place. To restore the original appearance immediately, disable the relevant plugin or uninstall the tool, then reinstall the application from its original source. You can also uninstall the tool from the repository with `sudo ./kos-cb uninstall`.

### Tor Browser updates

Tor Browser replaces its archive when it updates itself. If you use Tor Browser Launcher, run the rescan command again. For a manually unpacked copy, pass the path to the archive directly if you have write access.

```sh
kos-cb ~/Applications/tor-browser/Browser/browser/omni.ja
```

### Understanding the output

- `patched` means the tool wrote the updated archive. If the theme already matches, the next run prints `skip` and leaves the file byte-for-byte identical.
- `skip …: no caption stylesheet` means the archive contains none of the stylesheets recognized by the enabled plugins. For mail clients, check that the mail plugin is enabled.
- `no Firefox browser archives found` means the scan found no target archives. If the installer already printed `installed`, the commands and any selected hook remain installed. Check the application paths and enabled plugins, then rescan.
- `failed` means the tool encountered an error. If the archive structure, CSS rules or historical theme fail validation, the tool preserves the original archive and continues checking the other targets. See [archive validation and migration](docs/compatibility.en.md#archive-validation-and-migration).

## Upstream and license

The button design comes from `shared/firefox/window-buttons.css` and `tools/integration/firefox_buttons.py` in [NextKde/NextKde](https://github.com/NextKde/NextKde/tree/324aabe0ce72e944955503a37b7c0b3297b84a97) at commit `324aabe0ce72e944955503a37b7c0b3297b84a97`.

NextKDE and this project are both licensed under [GPL-3.0-or-later](LICENSE).
