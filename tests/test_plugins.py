"""Plugin discovery, cache layout and installation in temporary directories."""

import contextlib
import io
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from lib.common import Paths
from lib.core.cache import cache_patterns, clear_cache
from lib.deployment.install import install, set_plugin
from lib.deployment.uninstall import uninstall
from lib.hooks.manager import HOOKS
from lib.plugins import Registry, load_plugin_file, load_plugins, optional_source

SCRIPT = Path(__file__).resolve().parents[1] / "kos-caption-buttons"


class ToolTestCase(unittest.TestCase):
    def setUp(self):
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.home = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.stack.enter_context(mock.patch.dict(os.environ, XDG_DATA_HOME=str(self.home / "xdg")))

        self.paths = Paths(root=self.home)
        self.registry = Registry(self.paths)


class CacheTests(ToolTestCase):
    def test_cache_directories_for_supported_browsers(self):
        expected = {
            "/usr/lib/firefox/browser/omni.ja": "mozilla/firefox",
            "/usr/lib/firefox-developer-edition/browser/omni.ja": "mozilla/firefox",
            "/opt/firefox-esr/browser/omni.ja": "mozilla/firefox",
            "/usr/lib/librewolf/browser/omni.ja": "librewolf",
            "/usr/lib/floorp/browser/omni.ja": "floorp",
            "/opt/zen-browser-bin/browser/omni.ja": "zen",
            "/opt/waterfox/browser/omni.ja": "browserworks/waterfox",
            "/opt/mullvad-browser/browser/omni.ja": "mullvad/mullvadbrowser",
            "/usr/lib/firedragon/browser/omni.ja": "firedragon",
            "/usr/lib/icecat/browser/omni.ja": "gnu/icecat",
            "/opt/tor-browser/browser/omni.ja": "torproject/tor-browser",
        }
        for jar, prefix in expected.items():
            patterns = cache_patterns(Path(jar), self.registry)
            self.assertIn(f"{prefix}/*/startupCache", patterns, jar)

    def test_mullvad_cache_follows_rewritten_home(self):
        home = self.home
        portable = home / ".mullvad-browser" / ".cache" / "mullvad" / "mullvadbrowser" / "p" / "startupCache"
        portable.mkdir(parents=True)
        kept = home / ".cache" / "mozilla" / "firefox" / "p" / "startupCache"
        kept.mkdir(parents=True)
        clear_cache(home / "opt/mullvad-browser/browser/omni.ja", self.registry, homes=[home])
        self.assertFalse(portable.exists())
        self.assertTrue(kept.exists())

    def test_tor_bundle_cache_is_next_to_the_launcher(self):
        root = self.home
        bundle = root / "TorBrowser" / "Browser"
        cache = bundle / ".cache" / "torproject" / "tor-browser" / "p" / "startupCache"
        cache.mkdir(parents=True)
        (cache / "entry").write_text("stale")
        linked = bundle / ".cache" / "torproject" / "linked" / "startupCache"
        linked.parent.mkdir()
        outside = root / "outside"
        outside.mkdir()
        linked.symlink_to(outside, target_is_directory=True)
        jar = bundle / "browser" / "omni.ja"
        clear_cache(jar, self.registry, homes=[])
        self.assertFalse(cache.exists())
        self.assertTrue(linked.is_symlink())
        self.assertTrue(outside.exists())


class PluginTests(ToolTestCase):
    def test_loads_bundled_browser_plugin_by_default(self):
        loaded = self.registry.modules
        self.assertIn("beyond-firefox", [module.ID for module in loaded])

    def test_thunderbird_is_not_loaded_from_repository_plugins(self):
        loaded = load_plugins(directories=[SCRIPT.parent / "plugins"])
        self.assertNotIn("thunderbird", [module.ID for module in loaded])

    def test_optional_thunderbird_plugin_covers_only_mail_archives(self):
        source = optional_source(self.paths, "thunderbird")
        self.assertIsNotNone(source)
        self.assertEqual(source.name, "thunderbird.py")
        module = load_plugin_file(source)
        self.assertEqual(module.ID, "thunderbird")
        self.assertTrue(module.wants(Path("/usr/lib/thunderbird/omni.ja")))
        self.assertTrue(module.wants(Path("/opt/thunderbird-bin/omni.ja")))
        self.assertTrue(module.wants(Path("/opt/betterbird/omni.ja")))
        self.assertFalse(module.wants(Path("/usr/lib/thunderbird/browser/omni.ja")))
        self.assertFalse(module.wants(Path("/usr/lib/firefox/browser/omni.ja")))
        self.assertFalse(module.wants(Path("/usr/lib/thunderbird/other.ja")))
        self.assertIsNone(optional_source(self.paths, "beyond-firefox"))
        self.assertIsNone(optional_source(self.paths, "../thunderbird"))

    def test_a_later_plugin_cannot_replace_an_id(self):
        first = self.home / "a"
        second = self.home / "b"
        for directory, label in ((first, "first"), (second, "second")):
            directory.mkdir()
            (directory / f"{label}.py").write_text(
                "ID = 'extra'\nCACHE_DIRS = {'extra-browser': ('%s',)}\n" % label
            )
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            loaded = load_plugins(directories=[first, second])
        self.assertEqual([module.ID for module in loaded], ["extra"])
        self.assertEqual(loaded[0].CACHE_DIRS["extra-browser"], ("first",))
        self.assertIn("already loaded", err.getvalue())

    def test_tor_launcher_bundle_is_discovered_from_its_home(self):
        home = self.home
        jar = home / ".local/share/torbrowser/tbb/x86_64/tor-browser/Browser/browser/omni.ja"
        jar.parent.mkdir(parents=True)
        jar.write_bytes(b"placeholder")
        self.assertEqual(self.registry.tor_bundles(home), [jar])


class InstallTests(ToolTestCase):
    def setUp(self):
        super().setUp()
        self.shortcut = self.paths.shortcut
        self.hook = self.home / HOOKS["pacman"]
        self.stack.enter_context(mock.patch("os.geteuid", return_value=0))
        self.patch_all = self.stack.enter_context(mock.patch("lib.deployment.install.patch_all", return_value=0))
        self.stack.enter_context(mock.patch("lib.hooks.manager.shutil.which", return_value="/usr/bin/pacman"))
        (self.home / "etc").mkdir()
        (self.home / "etc/os-release").write_text("ID=arch\n")
        self.stack.enter_context(contextlib.redirect_stdout(io.StringIO()))

    def test_install_manage_optional_plugin_and_uninstall(self):
        self.assertEqual(install(self.paths, []), 0)
        self.assertEqual(self.paths.binary.read_bytes(), SCRIPT.read_bytes())
        self.assertTrue(os.access(self.paths.binary, os.X_OK))
        self.assertTrue((self.paths.home / "lib/core/archive.py").is_file())
        result = subprocess.run([self.shortcut, "doctor", "--no-hook"], cwd=self.home,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("manual -> manual", result.stdout)
        self.assertIn("Exec = /usr/local/bin/kos-caption-buttons hook pacman", self.hook.read_text())
        self.assertTrue((self.paths.plugins / "beyond_firefox.py").is_file())
        source = self.paths.optional / "thunderbird.py"
        enabled = self.paths.plugins / "thunderbird.py"
        self.assertTrue(source.is_file())
        self.assertFalse(enabled.exists())
        self.patch_all.assert_called_once_with(self.paths, [], "pacman", system_only=True)

        self.assertEqual(set_plugin(self.paths, "thunderbird", True), 0)
        self.assertEqual(enabled.read_bytes(), source.read_bytes())
        self.assertEqual(set_plugin(self.paths, "thunderbird", False), 0)
        self.assertFalse(enabled.exists())
        self.assertTrue(source.is_file())

        self.assertEqual(uninstall(self.paths), 0)
        self.assertFalse(self.shortcut.is_symlink())
        self.assertFalse(self.paths.record.exists())
        self.assertFalse((self.paths.home / "lib").exists())
        for path in (self.paths.binary, self.hook, source, self.paths.plugins / "beyond_firefox.py"):
            self.assertFalse(path.exists(), path)

    def test_short_and_long_commands_match_in_checkout_and_after_reinstall(self):
        expected = subprocess.check_output([SCRIPT, "--help"])
        self.assertIn(b"kos-cb", expected)
        self.assertEqual(subprocess.check_output([SCRIPT.with_name("kos-cb"), "--help"]), expected)
        for _ in range(2):
            self.assertEqual(install(self.paths, []), 0)
            self.assertTrue(self.shortcut.is_symlink())
            self.assertTrue(self.shortcut.samefile(self.paths.binary))
            self.assertEqual(subprocess.check_output([self.shortcut, "--help"]), expected)

    def test_install_and_uninstall_preserve_an_unrelated_short_command(self):
        self.shortcut.parent.mkdir(parents=True)
        self.shortcut.write_text("unrelated")
        with contextlib.redirect_stderr(io.StringIO()) as warnings:
            self.assertEqual(install(self.paths, []), 0)
        self.assertIn(str(self.paths.binary), warnings.getvalue())
        self.assertEqual(uninstall(self.paths), 0)
        self.assertEqual(self.shortcut.read_text(), "unrelated")

    def test_install_and_uninstall_preserve_a_foreign_dangling_symlink(self):
        self.shortcut.parent.mkdir(parents=True)
        self.shortcut.symlink_to("another-tool")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(install(self.paths, []), 0)
        self.assertEqual(uninstall(self.paths), 0)
        self.assertEqual(os.readlink(self.shortcut), "another-tool")

    def test_install_flags_control_thunderbird(self):
        enabled = self.paths.plugins / "thunderbird.py"
        self.assertEqual(install(self.paths, ["--thunderbird"]), 0)
        self.assertTrue(enabled.is_file())
        self.assertEqual(install(self.paths, ["--without-thunderbird"]), 0)
        self.assertFalse(enabled.exists())


if __name__ == "__main__":
    unittest.main()
