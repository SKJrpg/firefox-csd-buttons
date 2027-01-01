# Plugin development

[简体中文](plugins.md) · **English**

[Back to the README](../README.en.md) · [Target paths and archive formats](compatibility.en.md) · [Running tests](../CONTRIBUTING.en.md)

Upstream NextKDE styles official Firefox through `userChrome.css`. In this project, plugins identify the `omni.ja` archives, stylesheets and cache locations to process. The [patch module](../lib/core/patch.py) handles archive validation, theme migration and writes.

## Plugin locations

| Purpose | Repository path | Installed location |
| --- | --- | --- |
| Default browser plugin | [plugins/beyond_firefox.py](../plugins/beyond_firefox.py) | `/usr/local/lib/kos-caption-buttons/plugins/` |
| Optional mail plugin | [plugins/optional/thunderbird.py](../plugins/optional/thunderbird.py) | `/usr/local/lib/kos-caption-buttons/optional/` |
| Personal plugins | Maintained by the user | `$XDG_DATA_HOME/kos/caption-buttons/plugins/`, or `~/.local/share/kos/caption-buttons/plugins/` by default |

When run from a checkout, the script searches the adjacent `plugins/` directory before the system `plugins/` directory. Manual runs by unprivileged users also search their personal plugin directory. Within each directory it loads top-level `.py` files in filename order, skipping names that start with `_`. For each `ID`, the first plugin to load successfully takes precedence.

> [!WARNING]
> Importing a plugin executes its Python code. The loader can detect a duplicate `ID` only after import. Load only plugins you trust. Root skips personal plugins. Package hooks load only installed system plugins and use `wants(path)` to filter transaction archives.

`install` copies the default and optional plugins into separate directories. `enable thunderbird` copies the optional plugin into the system `plugins/` directory and rescans. `disable thunderbird` removes the enabled copy. Uninstalling removes plugins whose contents match the installation record. Additional `.py` files and personal plugin directories are left intact.

## Plugin interface

Every plugin needs a nonempty `ID`. The other fields and functions are optional. Path arguments use `pathlib.Path`.

| Name | Purpose |
| --- | --- |
| `ID` | A unique identifier such as `beyond-firefox` |
| `SHEETS` | A sequence of stylesheet definitions. Each entry supplies the archive path `name` as bytes, the window URL `document`, the root selector `root` and a unique insertion point `anchor`. For a given path, the first definition wins |
| `CACHE_DIRS` | Maps each application installation directory name to a sequence of directories relative to `.cache`. The script uses these to locate each profile's `startupCache` |
| `PORTABLE_HOMES` | For applications that override `HOME`, maps the installation directory name to a path relative to the user's home directory |
| `wants(path)` | Decides whether to accept an archive path during a package lookup or hook |
| `discover(roots, homes)` | Returns archive paths found during automatic scanning. `roots` contains `/usr/lib`, `/usr/lib64` and `/opt`. The script supplies the home directories in `homes` |
| `tor_bundles(home)` | Finds Tor Browser Launcher installations under the given home directory. The browser plugin also calls it from `discover` |

## Adding a target

1. If the application uses `browser/omni.ja` and the same `browser.css`, check whether the default plugin already discovers it. A different cache location may only require another `CACHE_DIRS` entry.
2. If the application uses its own stylesheet, follow the mail plugin's `SHEETS` definition and test `wants` and `discover` separately. When given an archive path directly, the script checks every loaded stylesheet definition. The `wants` function alone cannot restrict writes.
3. For automatic patching, check `PATTERNS` and `RPM_FILTERS` in the [hook rules](../lib/hooks/__init__.py). APT looks up files from the unpack list. Plugins do not add hook rules automatically.
4. Use temporary archives to test the first write, a repeat run and rejection of mismatched input. For optional plugins, test both the default disabled state and the enabled state.
