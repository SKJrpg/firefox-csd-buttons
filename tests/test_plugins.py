"""Plugin discovery, cache layout and installation in temporary directories."""

import contextlib
import io
import os
import subprocess
import tempfile
import unittest
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "kos-caption-buttons"


class ToolTestCase(unittest.TestCase):
    def setUp(self):
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.home = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.stack.enter_context(mock.patch.dict(os.environ, XDG_DATA_HOME=str(self.home / "xdg")))

        # The executable has no .py suffix. Give each test a fresh plugin cache.
        loader = SourceFileLoader("caption_buttons", str(SCRIPT))
        self.tool = module_from_spec(spec_from_loader(loader.name, loader))
        loader.exec_module(self.tool)
        self.tool.LIB = self.home / "lib" / "plugins"
        self.tool.OPTIONAL = self.home / "lib" / "optional"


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
            patterns = self.tool.cache_patterns(Path(jar))
            self.assertIn(f"{prefix}/*/startupCache", patterns, jar)

    def test_mullvad_cache_follows_rewritten_home(self):
        home = self.home
        portable = home / ".mullvad-browser" / ".cache" / "mullvad" / "mullvadbrowser" / "p" / "startupCache"
        portable.mkdir(parents=True)
        kept = home / ".cache" / "mozilla" / "firefox" / "p" / "startupCache"
        kept.mkdir(parents=True)
        self.tool.clear_cache(Path("/opt/mullvad-browser/browser/omni.ja"), homes=[home])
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
        self.tool.clear_cache(jar, homes=[])
        self.assertFalse(cache.exists())
        self.assertTrue(linked.is_symlink())
        self.assertTrue(outside.exists())


class PluginTests(ToolTestCase):
    def test_loads_bundled_browser_plugin_by_default(self):
        loaded = self.tool.plugins()
        self.assertIn("beyond-firefox", [module.ID for module in loaded])

    def test_thunderbird_is_not_loaded_from_repository_plugins(self):
        loaded = self.tool.plugins(directories=[SCRIPT.parent / "plugins"])
        self.assertNotIn("thunderbird", [module.ID for module in loaded])

    def test_optional_thunderbird_plugin_covers_only_mail_archives(self):
        source = self.tool.optional_source("thunderbird")
        self.assertIsNotNone(source)
        self.assertEqual(source.name, "thunderbird.py")
        module = self.tool.load_plugin_file(source)
        self.assertEqual(module.ID, "thunderbird")
        self.assertTrue(module.wants(Path("/usr/lib/thunderbird/omni.ja")))
        self.assertTrue(module.wants(Path("/opt/thunderbird-bin/omni.ja")))
        self.assertTrue(module.wants(Path("/opt/betterbird/omni.ja")))
        self.assertFalse(module.wants(Path("/usr/lib/thunderbird/browser/omni.ja")))
        self.assertFalse(module.wants(Path("/usr/lib/firefox/browser/omni.ja")))
        self.assertFalse(module.wants(Path("/usr/lib/thunderbird/other.ja")))
        self.assertIsNone(self.tool.optional_source("beyond-firefox"))
        self.assertIsNone(self.tool.optional_source("../thunderbird"))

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
            loaded = self.tool.plugins(directories=[first, second])
        self.assertEqual([module.ID for module in loaded], ["extra"])
        self.assertEqual(loaded[0].CACHE_DIRS["extra-browser"], ("first",))
        self.assertIn("already loaded", err.getvalue())

    def test_tor_launcher_bundle_is_discovered_from_its_home(self):
        home = self.home
        jar = home / ".local/share/torbrowser/tbb/x86_64/tor-browser/Browser/browser/omni.ja"
        jar.parent.mkdir(parents=True)
        jar.write_bytes(b"placeholder")
        self.assertEqual(self.tool.tor_bundles(home), [jar])


class InstallTests(ToolTestCase):
    def setUp(self):
        super().setUp()
        self.tool.BIN = self.home / "bin" / SCRIPT.name
        self.shortcut = self.tool.BIN.with_name("kos-cb")
        self.tool.HOOK = self.home / "hooks" / "zz-kos-caption-buttons.hook"
        self.tool.require_root = mock.Mock(return_value=True)
        self.tool.patch_all = mock.Mock(return_value=0)
        self.stack.enter_context(mock.patch.object(os, "chown"))
        self.stack.enter_context(contextlib.redirect_stdout(io.StringIO()))

    def test_install_manage_optional_plugin_and_uninstall(self):
        tool = self.tool
        self.assertEqual(tool.install(), 0)
        self.assertEqual(tool.BIN.read_bytes(), SCRIPT.read_bytes())
        self.assertTrue(os.access(tool.BIN, os.X_OK))
        self.assertIn("Exec = /usr/local/bin/kos-caption-buttons", tool.HOOK.read_text())
        self.assertTrue((tool.LIB / "beyond_firefox.py").is_file())
        source = tool.OPTIONAL / "thunderbird.py"
        enabled = tool.LIB / "thunderbird.py"
        self.assertTrue(source.is_file())
        self.assertFalse(enabled.exists())
        tool.patch_all.assert_called_once_with(tokens=[])

        self.assertEqual(tool.enable("thunderbird"), 0)
        self.assertEqual(enabled.read_bytes(), source.read_bytes())
        self.assertEqual(tool.disable("thunderbird"), 0)
        self.assertFalse(enabled.exists())
        self.assertTrue(source.is_file())

        self.assertEqual(tool.uninstall(), 0)
        self.assertFalse(self.shortcut.is_symlink())
        for path in (tool.BIN, tool.HOOK, source, tool.LIB / "beyond_firefox.py"):
            self.assertFalse(path.exists(), path)

    def test_short_and_long_commands_match_in_checkout_and_after_reinstall(self):
        expected = subprocess.check_output([SCRIPT, "--help"])
        self.assertIn(b"kos-cb", expected)
        self.assertEqual(subprocess.check_output([SCRIPT.with_name("kos-cb"), "--help"]), expected)
        for _ in range(2):
            self.assertEqual(self.tool.install(), 0)
            self.assertTrue(self.shortcut.is_symlink())
            self.assertTrue(self.shortcut.samefile(self.tool.BIN))
            self.assertEqual(subprocess.check_output([self.shortcut, "--help"]), expected)

    def test_install_and_uninstall_preserve_an_unrelated_short_command(self):
        self.shortcut.parent.mkdir()
        self.shortcut.write_text("unrelated")
        with contextlib.redirect_stderr(io.StringIO()) as warnings:
            self.assertEqual(self.tool.install(), 0)
        self.assertIn(str(self.tool.BIN), warnings.getvalue())
        self.assertEqual(self.tool.uninstall(), 0)
        self.assertEqual(self.shortcut.read_text(), "unrelated")

    def test_install_and_uninstall_preserve_a_foreign_dangling_symlink(self):
        self.shortcut.parent.mkdir()
        self.shortcut.symlink_to("another-tool")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(self.tool.install(), 0)
        self.assertEqual(self.tool.uninstall(), 0)
        self.assertEqual(os.readlink(self.shortcut), "another-tool")

    def test_install_flags_control_thunderbird(self):
        enabled = self.tool.LIB / "thunderbird.py"
        self.assertEqual(self.tool.install(["--thunderbird"]), 0)
        self.assertTrue(enabled.is_file())
        self.assertEqual(self.tool.install(["--without-thunderbird"]), 0)
        self.assertFalse(enabled.exists())


if __name__ == "__main__":
    unittest.main()
