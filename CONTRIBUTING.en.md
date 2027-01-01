# Contributing

[简体中文](CONTRIBUTING.md) · **English**

[Back to the README](README.en.md) · [Plugin development](docs/plugins.en.md) · [Compatibility and test results](docs/compatibility.en.md)

One command dispatches to separate runtime modules and application plugins. The unit tests run on Linux with the Python 3.9+ standard library. When available, `apt-config` also checks the APT hook syntax. During development, you can run the script from the repository root without installing the system hook.

## Where to make changes

| Path | Purpose |
| --- | --- |
| [kos-caption-buttons](kos-caption-buttons) | The `kos-cb` launcher loads modules by subcommand |
| [lib/core/](lib/core/) | Target selection, theme rendering, archive validation and rebuilding, startup caches |
| [lib/hooks/](lib/hooks/) | Host detection, backend selection, hook generation and transaction processing. Empty transactions exit immediately |
| [lib/packages/](lib/packages/) | Local file lists from pacman, dpkg and RPM |
| [lib/deployment/](lib/deployment/) | Installation, switching backends, rollback on deployment failure and removal |
| [lib/diagnostics/](lib/diagnostics/) | Read-only `doctor` checks, independent of the installer and application plugins |
| [lib/plugins.py](lib/plugins.py) | Application plugin loading order and interfaces |
| [plugins/](plugins/) | Built-in browser support and optional plugins under `optional/`. See [plugin development](docs/plugins.en.md) |
| [tests/test_hooks.py](tests/test_hooks.py) | Simulated hosts, transaction input, installation records and backend changes |
| [tests/test_patch.py](tests/test_patch.py) | Command-line tests for standard ZIPs, Mozilla-optimized archives, compression, theme migration, invalid inputs and simulated upgrades |
| [tests/test_plugins.py](tests/test_plugins.py) | Plugin discovery, startup caches and tests for installing, enabling, disabling and uninstalling in temporary directories |
| [tests/fixtures/](tests/fixtures/) | CSS samples for byte-for-byte comparisons |
| [docs/compatibility.en.md](docs/compatibility.en.md) | Target paths, supported formats, archive checks and desktop observations |

## Local checks

Run these commands from the repository root as a regular user. The tests build archives in temporary directories and run offline without an installed browser.

```sh
./kos-cb --help
./kos-cb doctor
python3 -B -m unittest discover -s tests -v
git diff --check
```

[GitHub Actions](.github/workflows/tests.yml) checks the command-line entry point and runs the test suite on Python 3.12, 3.13 and 3.14 for pull requests and pushes to `main`. The tests simulate privileged installation operations and never run package installation transactions.

## Try it on a copy of the archive

This example copies a system Firefox archive to a temporary directory, applies the patch twice and compares the two results byte for byte. Adjust the source path for other browsers. Run it from the repository root without `sudo`.

```sh
(
    set -eu
    workdir=$(mktemp -d)
    echo "$workdir"
    mkdir "$workdir/browser"
    jar="$workdir/browser/omni.ja"
    cp /usr/lib/firefox/browser/omni.ja "$jar"
    python3 -B kos-cb "$jar"
    cp "$jar" "$workdir/first.ja"
    python3 -B kos-cb "$jar"
    cmp "$workdir/first.ja" "$jar"
)
```

With a clean, compatible archive, expect `patched` on the first run, `skip` on the second and no output from `cmp`. If both runs report a missing stylesheet, check that the archive matches an enabled plugin. The copies remain in the temporary directory printed by the command.

## Submitting changes

- Use UTF-8 and LF line endings. Indent Python with four spaces and workflow files with two. See [.editorconfig](.editorconfig). Keep the script executable.
- Keep the Chinese and English (`*.en.md`) versions of each guide in sync. Check language links, command examples and section anchors.
- When fixing patch behavior, add regression tests for successful writes, repeated runs and invalid input. Verify that a failed validation leaves the original archive intact.
- The historical CSS samples come from `db0470d` (early theme), `31665fc` (previous NextKDE theme) and `c84a64a` (current expected appearance). Avoid reformatting fixtures or overwriting historical output with the current renderer. When changing the theme, keep the old samples, document the source of new ones and test migration.
- Follow the existing commit style with short English subjects that start with a verb. In pull requests, explain why the change is needed and list the commands you ran and their results. For compatibility changes, report archive tests and desktop checks separately.
- When reporting a problem, include the application version, installation source, steps to reproduce and relevant output. Redact usernames and private paths. Please keep full `omni.ja` archives and browser profiles out of the report.
