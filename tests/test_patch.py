import contextlib
import io
import os
import runpy
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "kos-caption-buttons"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
CSS_NAME = "chrome/browser/skin/classic/browser/browser.css"
BEGIN = b"/* NextKde Firefox buttons: begin */"
END = b"/* NextKde Firefox buttons: end */"

CLEAN = (FIXTURES / "browser-clean.css").read_bytes()
CURRENT = (FIXTURES / "browser-nextkde-c84a64a.css").read_bytes()
LEGACY = (FIXTURES / "browser-kos-omni-trial.css").read_bytes()
OLD_NEXTKDE = (FIXTURES / "browser-nextkde-31665fc.css").read_bytes()
PAYLOADS = {
    "first.txt": b"first file\n" * 80,
    CSS_NAME: CLEAN,
    "third.txt": b"third file\n" * 80,
    "last.txt": b"last file\n" * 80,
}


def standard_zip(css, css_compressed=False):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name, payload in PAYLOADS.items():
            entry = zipfile.ZipInfo(name)
            if name != CSS_NAME or css_compressed:
                entry.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(entry, css if name == CSS_NAME else payload)
    return stream.getvalue()


def shift_offsets(directory, shift):
    directory = bytearray(directory)
    cursor = 0
    while cursor < len(directory):
        if directory[cursor:cursor + 4] != b"PK\x01\x02":
            raise AssertionError("invalid central directory in test archive")
        lengths = struct.unpack_from("<HHH", directory, cursor + 28)
        local, = struct.unpack_from("<I", directory, cursor + 42)
        struct.pack_into("<I", directory, cursor + 42, local + shift)
        cursor += 46 + sum(lengths)
    return bytes(directory)


def optimized_zip(css, preloaded_count, boundary_shift=0):
    standard = standard_zip(css)
    end = bytearray(standard[-22:])
    directory_size, local_size = struct.unpack_from("<II", end, 12)
    data_start = 4 + directory_size + len(end)
    with zipfile.ZipFile(io.BytesIO(standard)) as archive:
        entries = archive.infolist()
        cutoff = local_size
        if preloaded_count < len(entries):
            cutoff = entries[preloaded_count].header_offset
    boundary = data_start + cutoff + boundary_shift if preloaded_count else 0
    directory = shift_offsets(standard[local_size:-22], data_start)
    struct.pack_into("<I", end, 16, 4)
    return struct.pack("<I", boundary) + directory + end + standard[:local_size] + end


def as_standard(data):
    """Move the optimized directory back so zipfile can check the payloads."""
    end = bytearray(data[-22:])
    directory_size, directory_offset = struct.unpack_from("<II", end, 12)
    if directory_offset != 4:
        return data, 0
    end_at = 4 + directory_size
    data_start = end_at + 22
    if data[end_at:data_start] != end:
        raise AssertionError("optimized ZIP end records differ")
    records = data[data_start:-22]
    directory = shift_offsets(data[4:end_at], -data_start)
    struct.pack_into("<I", end, 16, len(records))
    return records + directory + end, data_start


class PatchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.jar = self.root / "browser" / "omni.ja"
        self.jar.parent.mkdir()

    def cli(self, *paths, stdin_path=None, env=None):
        command = [sys.executable, SCRIPT, *paths]
        run_env = None if env is None else {**os.environ, **env}
        if stdin_path is None:
            return subprocess.run(
                command, stdin=subprocess.DEVNULL, text=True, capture_output=True, timeout=10,
                env=run_env,
            )
        # Write the target before launch so the hook's nonblocking read sees it.
        read_fd, write_fd = os.pipe()
        with os.fdopen(read_fd) as stream:
            with os.fdopen(write_fd, "w") as targets:
                targets.write(f"{stdin_path}\n")
            return subprocess.run(
                command, stdin=stream, text=True, capture_output=True, timeout=10,
                env=run_env,
            )

    def assert_patched(self, result, jar=None):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"patched {jar or self.jar}", result.stdout)

    def assert_rejected(self, data, reason):
        self.jar.write_bytes(data)
        result = self.cli(self.jar)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(f"failed {self.jar}:", result.stderr)
        self.assertIn(reason, result.stderr)
        self.assertEqual(self.jar.read_bytes(), data)
        self.assertFalse(self.jar.with_name("omni.ja.kos-new").exists())

    def inspect(self, data, css=CURRENT):
        standard, data_start = as_standard(data)
        with zipfile.ZipFile(io.BytesIO(standard)) as archive:
            self.assertEqual(archive.namelist(), list(PAYLOADS))
            self.assertIsNone(archive.testzip())
            for name, payload in PAYLOADS.items():
                self.assertEqual(archive.read(name), css if name == CSS_NAME else payload)
            return [
                (entry.filename, data_start + entry.header_offset + 30
                 + len(entry.filename.encode("ascii")) + len(entry.extra) + entry.compress_size)
                for entry in archive.infolist()
            ]

    def test_first_application_and_byte_identical_repeat(self):
        for optimized, archive in ((False, standard_zip(CLEAN)), (True, optimized_zip(CLEAN, 3))):
            with self.subTest(optimized=optimized):
                self.jar.write_bytes(archive)
                self.assert_patched(self.cli(self.jar))
                patched = self.jar.read_bytes()
                self.assertEqual(patched[4:8] == b"PK\x01\x02", optimized)
                self.inspect(patched)
                result = self.cli(self.jar)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f"skip {self.jar}", result.stdout)
                self.assertEqual(self.jar.read_bytes(), patched)

    def test_preload_boundary_inside_entry(self):
        delta = len(CURRENT) - len(CLEAN)
        for shift in (1, 64):
            with self.subTest(shift=shift):
                archive = optimized_zip(CLEAN, 1, boundary_shift=shift)
                before = int.from_bytes(archive[:4], "little")
                self.jar.write_bytes(archive)
                self.assert_patched(self.cli(self.jar))
                patched = self.jar.read_bytes()
                self.assertEqual(int.from_bytes(patched[:4], "little"), before + delta)
                self.inspect(patched)

    def test_compressed_stylesheet(self):
        self.jar.write_bytes(standard_zip(CLEAN, css_compressed=True))
        with zipfile.ZipFile(self.jar) as archive:
            self.assertEqual(archive.getinfo(CSS_NAME).compress_type, zipfile.ZIP_DEFLATED)
        self.assert_patched(self.cli(self.jar))
        patched = self.jar.read_bytes()
        with zipfile.ZipFile(self.jar) as archive:
            self.assertEqual(archive.getinfo(CSS_NAME).compress_type, zipfile.ZIP_DEFLATED)
            self.assertEqual(archive.read(CSS_NAME), CURRENT)
        self.inspect(patched)
        result = self.cli(self.jar)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"skip {self.jar}", result.stdout)
        self.assertEqual(self.jar.read_bytes(), patched)

    def test_migrates_frozen_historical_themes(self):
        for name, css in (("kos-omni-trial", LEGACY), ("NextKDE 31665fc", OLD_NEXTKDE)):
            for preloaded_count in (None, 2):
                with self.subTest(theme=name, preloaded_count=preloaded_count):
                    archive = (
                        standard_zip(css) if preloaded_count is None else optimized_zip(css, preloaded_count)
                    )
                    self.jar.write_bytes(archive)
                    self.assert_patched(self.cli(self.jar))
                    patched = self.jar.read_bytes()
                    entries = self.inspect(patched)
                    if preloaded_count is not None:
                        self.assertEqual(int.from_bytes(patched[:4], "little"), entries[1][1])

    def test_preserves_hand_edited_theme(self):
        edited = CURRENT.replace(b"#ff5f57", b"#123456", 1)
        self.assertNotEqual(edited, CURRENT)
        self.assert_rejected(standard_zip(edited), "unrecognized or modified theme block")

    def test_rejects_bad_theme_markers(self):
        cases = (
            (CURRENT.replace(BEGIN, b""), "missing theme begin marker"),
            (CURRENT.replace(END, b""), "missing theme end marker"),
            (CURRENT.replace(BEGIN, b"").replace(END, b""), "missing both theme markers"),
            (CURRENT.replace(BEGIN, BEGIN + b"\n" + BEGIN), "duplicate theme begin marker"),
            (CURRENT.replace(END, END + b"\n" + END), "duplicate theme end marker"),
            (CURRENT.replace(BEGIN, b"TEMP").replace(END, BEGIN).replace(b"TEMP", END),
             "theme end marker precedes begin marker"),
        )
        for css, reason in cases:
            with self.subTest(reason=reason):
                self.assert_rejected(standard_zip(css), reason)

    def test_rejects_modified_legacy_patch(self):
        self.assert_rejected(
            standard_zip(LEGACY.replace(b"#ff5f57", b"#123456", 1)), "close button",
        )
        self.assert_rejected(
            standard_zip(LEGACY.replace(b"--titlebar-button-spacing: 6px", b"--titlebar-button-spacing: 9px", 1)),
            "hover block",
        )

    def test_batch_checks_other_targets_after_failure(self):
        edited = standard_zip(CURRENT.replace(b"#ff5f57", b"#123456", 1))
        self.jar.write_bytes(edited)
        good = self.root / "other.ja"
        good.write_bytes(standard_zip(CLEAN))
        result = self.cli(self.jar, good)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(f"failed {self.jar}:", result.stderr)
        self.assertIn(f"patched {good}", result.stdout)
        self.assertEqual(self.jar.read_bytes(), edited)
        self.inspect(good.read_bytes())

    def test_optimized_preload_boundary(self):
        # CSS is second, so these cases cover the middle, last, and outside
        # the preloaded prefix, as well as all entries and no prefetch.
        for count in (3, 2, 1, 4, 0):
            with self.subTest(preloaded_count=count):
                data = optimized_zip(CLEAN, count)
                before = self.inspect(data, CLEAN)
                original_boundary = int.from_bytes(data[:4], "little")
                self.jar.write_bytes(data)
                self.assert_patched(self.cli(self.jar))
                patched = self.jar.read_bytes()
                after = self.inspect(patched)
                boundary = int.from_bytes(patched[:4], "little")
                expected = original_boundary + (len(CURRENT) - len(CLEAN) if count >= 2 else 0)
                self.assertEqual(boundary, expected)
                self.assertEqual([name for name, end in before if end <= original_boundary],
                                 [name for name, end in after if end <= boundary])
                if count:
                    self.assertEqual(boundary, after[count - 1][1])

    def test_rejects_unexplained_optimized_layouts(self):
        data = optimized_zip(CLEAN, 2)
        for invalid in (len(data) + 1, 0xFFFFFFFF):
            with self.subTest(boundary=invalid):
                self.assert_rejected(invalid.to_bytes(4, "little") + data[4:], "preload boundary")
        directory_size, = struct.unpack_from("<I", data, len(data) - 10)
        bad_end = bytearray(data)
        bad_end[4 + directory_size + 8] ^= 1
        self.assert_rejected(bytes(bad_end), "end records differ")

        bad_local = bytearray(data)
        _, data_start = as_standard(data)
        bad_local[data_start + 14] ^= 1
        self.assert_rejected(bytes(bad_local), "local header disagrees with central directory")

    def test_rejects_corrupt_stylesheet_payload(self):
        data = standard_zip(CLEAN).replace(b"rebeccapurple", b"REBECCAPURPLE", 1)
        self.assert_rejected(data, "browser.css CRC is wrong")

    def test_hook_reapplies_after_archive_replacement(self):
        clean = optimized_zip(CLEAN, 2)
        self.jar.write_bytes(clean)
        self.assert_patched(self.cli(self.jar))
        first_patch = self.jar.read_bytes()

        package_copy = self.root / "package.ja"
        package_copy.write_bytes(clean)
        package_copy.replace(self.jar)
        self.assert_patched(self.cli(stdin_path=self.jar))
        self.inspect(self.jar.read_bytes())
        self.assertEqual(self.jar.read_bytes(), first_patch)

    def test_thunderbird_is_optional_and_patches_when_enabled(self):
        css = """\
.titlebar-min > .toolbarbutton-icon {
    background-image: -moz-symbolic-icon(window-minimize-symbolic);
}
.titlebar-max > .toolbarbutton-icon {
    background-image: -moz-symbolic-icon(window-maximize-symbolic);
}
.titlebar-restore > .toolbarbutton-icon {
    background-image: -moz-symbolic-icon(window-restore-symbolic);
}
.titlebar-close > .toolbarbutton-icon {
    background-image: -moz-symbolic-icon(window-close-symbolic);
}
.inline-toolbar,
.contentTabToolbar {
  appearance: none;
}
"""
        name = "chrome/classic/skin/classic/messenger/messenger.css"
        jar = self.root / "thunderbird" / "omni.ja"
        jar.parent.mkdir()
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            archive.writestr("keep.txt", b"untouched\n")
            archive.writestr(name, css)
        original = stream.getvalue()
        jar.write_bytes(original)

        # Thunderbird support is off unless the optional plugin is enabled.
        result = self.cli(jar)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"skip {jar}: no caption stylesheet", result.stdout)
        self.assertEqual(jar.read_bytes(), original)

        xdg = self.root / "xdg"
        plugin_dir = xdg / "kos" / "caption-buttons" / "plugins"
        plugin_dir.mkdir(parents=True)
        shutil.copyfile(
            SCRIPT.parent / "plugins" / "optional" / "thunderbird.py",
            plugin_dir / "thunderbird.py",
        )
        env = {"XDG_DATA_HOME": str(xdg)}
        self.assert_patched(self.cli(jar, env=env), jar)
        patched = jar.read_bytes()
        with zipfile.ZipFile(io.BytesIO(patched)) as archive:
            self.assertEqual(archive.read("keep.txt"), b"untouched\n")
            themed = archive.read(name).decode()
        self.assertIn('url("chrome://messenger/content/messenger.xhtml")', themed)
        self.assertIn(":root#messengerWindow[customtitlebar]", themed)
        self.assertNotIn("chrome://browser/content/browser.xhtml", themed)
        self.assertEqual(themed.count("background-image: var(--kos-visible-glyph, var(--kos-button-glyph));"), 4)
        self.assertNotIn("window-close-symbolic", themed)
        self.assertIn(".inline-toolbar,", themed)
        result = self.cli(jar, env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"skip {jar}", result.stdout)
        self.assertEqual(jar.read_bytes(), patched)

        broken = css.replace(".inline-toolbar,", ".inline-toolbar-renamed,", 1)
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            archive.writestr(name, broken)
        original = stream.getvalue()
        jar.write_bytes(original)
        result = self.cli(jar, env=env)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("caption anchor is missing", result.stderr)
        self.assertEqual(jar.read_bytes(), original)


class CacheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = runpy.run_path(str(SCRIPT))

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
            patterns = self.tool["cache_patterns"](Path(jar))
            self.assertIn(f"{prefix}/*/startupCache", patterns, jar)

    def test_mullvad_cache_follows_rewritten_home(self):
        home = self._home()
        portable = home / ".mullvad-browser" / ".cache" / "mullvad" / "mullvadbrowser" / "p" / "startupCache"
        portable.mkdir(parents=True)
        kept = home / ".cache" / "mozilla" / "firefox" / "p" / "startupCache"
        kept.mkdir(parents=True)
        self.tool["clear_cache"](Path("/opt/mullvad-browser/browser/omni.ja"), homes=[home])
        self.assertFalse(portable.exists())
        self.assertTrue(kept.exists())

    def test_tor_bundle_cache_is_next_to_the_launcher(self):
        root = self._home()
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
        self.tool["clear_cache"](jar, homes=[])
        self.assertFalse(cache.exists())
        self.assertTrue(linked.is_symlink())
        self.assertTrue(outside.exists())

    def test_shipped_plugin_is_the_work_nextkde_does_not_do(self):
        loaded = self.tool["plugins"]()
        self.assertIn("beyond-firefox", [module.ID for module in loaded])

    def test_thunderbird_is_not_loaded_from_repository_plugins(self):
        loaded = self.tool["plugins"](directories=[SCRIPT.parent / "plugins"])
        self.assertNotIn("thunderbird", [module.ID for module in loaded])

    def test_optional_thunderbird_plugin_covers_only_mail_archives(self):
        source = self.tool["optional_source"]("thunderbird")
        self.assertIsNotNone(source)
        self.assertEqual(source.name, "thunderbird.py")
        module = self.tool["load_plugin_file"](source)
        self.assertEqual(module.ID, "thunderbird")
        self.assertTrue(module.wants(Path("/usr/lib/thunderbird/omni.ja")))
        self.assertTrue(module.wants(Path("/opt/thunderbird-bin/omni.ja")))
        self.assertTrue(module.wants(Path("/opt/betterbird/omni.ja")))
        self.assertFalse(module.wants(Path("/usr/lib/thunderbird/browser/omni.ja")))
        self.assertFalse(module.wants(Path("/usr/lib/firefox/browser/omni.ja")))
        self.assertFalse(module.wants(Path("/usr/lib/thunderbird/other.ja")))
        self.assertIsNone(self.tool["optional_source"]("beyond-firefox"))
        self.assertIsNone(self.tool["optional_source"]("../thunderbird"))

    def test_a_later_plugin_cannot_replace_an_id(self):
        first = self._home() / "a"
        second = self._home() / "b"
        for directory, label in ((first, "first"), (second, "second")):
            directory.mkdir()
            (directory / f"{label}.py").write_text(
                "ID = 'extra'\nCACHE_DIRS = {'extra-browser': ('%s',)}\n" % label
            )
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            loaded = self.tool["plugins"](directories=[first, second])
        self.assertEqual([module.ID for module in loaded], ["extra"])
        self.assertEqual(loaded[0].CACHE_DIRS["extra-browser"], ("first",))
        self.assertIn("already loaded", err.getvalue())

    def test_tor_launcher_bundle_is_discovered_from_its_home(self):
        home = self._home()
        jar = home / ".local/share/torbrowser/tbb/x86_64/tor-browser/Browser/browser/omni.ja"
        jar.parent.mkdir(parents=True)
        jar.write_bytes(b"placeholder")
        self.assertEqual(self.tool["tor_bundles"](home), [jar])

    def _home(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        return Path(temp.name)


if __name__ == "__main__":
    unittest.main()
