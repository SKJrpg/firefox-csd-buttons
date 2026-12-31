# Plugin development

[简体中文](plugins.md) · **English**

[Back to the README](../README.en.md) · [Target paths and archive formats](compatibility.en.md) · [Running tests](../CONTRIBUTING.en.md)

Upstream NextKDE styles official Firefox through `userChrome.css`. In this project, plugins identify the `omni.ja` archives, stylesheets and cache locations to process. The [main script](../kos-caption-buttons) handles archive validation, theme migration and writes.

## Plugin locations

| Purpose | Repository path | Installed location |
| --- | --- | --- |
| Default browser plugin | [plugins/beyond_firefox.py](../plugins/beyond_firefox.py) | `/usr/local/lib/kos-caption-buttons/plugins/` |
| Optional mail plugin | [plugins/optional/thunderbird.py](../plugins/optional/thunderbird.py) | `/usr/local/lib/kos-caption-buttons/optional/` |
| Personal plugins | Maintained by the user | `$XDG_DATA_HOME/kos/caption-buttons/plugins/`, or `~/.local/share/kos/caption-buttons/plugins/` by default |

The script looks first in the adjacent `plugins/` directory, then in the system `plugins/` directory and finally in the current user's plugin directory. Within each directory it loads top-level `.py` files in filename order, skipping names that start with `_`. For each `ID`, the first plugin to load successfully takes precedence.

> [!WARNING]
> Importing a plugin executes its Python code. The loader can detect a duplicate `ID` only after import. Load only plugins you trust. When `sudo` or pacman runs the script, the account and environment variables may differ from those in your desktop session.

`install` copies the default and optional plugins into separate directories. `enable thunderbird` copies the optional plugin into the system `plugins/` directory and rescans. `disable thunderbird` removes the enabled copy. Uninstalling removes all top-level `.py` files from both system plugin directories and leaves the personal plugin directory intact.

## Plugin interface

Every plugin needs a nonempty `ID`. The other fields and functions are optional. Path arguments use `pathlib.Path`.

| Name | Purpose |
| --- | --- |
| `ID` | A unique identifier such as `beyond-firefox` |
| `SHEETS` | A sequence of stylesheet definitions. Each entry supplies the archive path `name` as bytes, the window URL `document`, the root selector `root` and a unique insertion point `anchor`. For a given path, the first definition wins |
| `CACHE_DIRS` | Maps each application installation directory name to a sequence of directories relative to `.cache`. The script uses these to locate each profile's `startupCache` |
| `PORTABLE_HOMES` | For applications that override `HOME`, maps the installation directory name to a path relative to the user's home directory |
| `wants(path)` | Decides whether to accept an archive path when looking up a package by name |
| `discover(roots, homes)` | Returns archive paths found during automatic scanning. `roots` contains `/usr/lib` and `/opt`. The script supplies the home directories in `homes` |
| `tor_bundles(home)` | Finds Tor Browser Launcher installations under the given home directory. The browser plugin also calls it from `discover` |

## Adding a target

1. If the application uses `browser/omni.ja` and the same `browser.css`, check whether the default plugin already discovers it. A different cache location may only require another `CACHE_DIRS` entry.
2. If the application uses its own stylesheet, follow the mail plugin's `SHEETS` definition and test `wants` and `discover` separately. When given an archive path directly, the script checks every loaded stylesheet definition. The `wants` function alone cannot restrict writes.
3. For automatic patching after pacman upgrades, check that `HOOK_TEXT` in the main script covers the target path. Plugins do not add hook rules automatically.
4. Use temporary archives to test the first write, a repeat run and rejection of mismatched input. For optional plugins, test both the default disabled state and the enabled state.
