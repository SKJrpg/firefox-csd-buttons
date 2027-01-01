"""Run hooks and installation against temporary system roots and local package lists."""

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from lib.common import Paths, atomic_write
from lib.core.targets import selected
from lib.deployment.install import install
from lib.deployment.uninstall import uninstall
from lib.diagnostics.doctor import doctor
from lib.hooks import apt, dnf4, dnf5, manager, pacman, runner
from lib.packages import files
from lib.plugins import Registry
from lib.state import read_record
from test_patch import CLEAN, CURRENT, standard_zip


class Host(unittest.TestCase):
    def setUp(self):
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.paths = Paths(self.root)
        self.stdout = self.stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.stderr = self.stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
        self.stack.enter_context(mock.patch("os.geteuid", return_value=0))
        self.scan = self.stack.enter_context(mock.patch("lib.deployment.install.patch_all", return_value=0))
        self.tools = {name: "/usr/bin/" + name for name in ("apt-get", "dpkg-query", "pacman", "rpm")}
        self.which = self.stack.enter_context(mock.patch("shutil.which", side_effect=self.tools.get))

    def write(self, path, text=""):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        return target

    def system(self, name):
        self.write("etc/os-release", f'ID="{name}"\nID_LIKE=arch\n')

    def dnf(self, version):
        self.system("fedora")
        self.tools["dnf"] = self.tools[version] = "/usr/bin/" + version
        if version == "dnf4":
            self.write("usr/lib/python3.12/site-packages/dnf-plugins/post-transaction-actions.py")
        else:
            self.write("usr/lib64/libdnf5/plugins/actions.so")

    def hook(self, name):
        return self.root / manager.HOOKS[name]

    def archive(self, filename):
        target = self.root / filename.lstrip("/")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(standard_zip(CLEAN))
        return target

    def event(self, *args, stdin=""):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            status = runner.run(self.paths, args, io.StringIO(stdin))
        self.assertEqual(output.getvalue(), "")
        self.assertEqual(status, 0, self.stderr.getvalue())


class SelectionTests(Host):
    def test_only_the_native_family_is_chosen(self):
        for distro, expected in (("debian", "apt"), ("ubuntu", "apt"), ("arch", "pacman"),
                                 ("cachyos", "pacman"), ("unknown", "manual")):
            with self.subTest(distro=distro):
                self.system(distro)
                self.assertEqual(manager.select(self.paths, "auto").backend, expected)
        self.assertEqual(manager.select(self.paths, "apt").backend, "apt")
        self.tools.pop("dpkg-query")
        self.system("debian")
        self.assertEqual(manager.select(self.paths, "auto").backend, "manual")

    def test_explicit_mode_must_work_before_writing(self):
        self.system("fedora")
        self.tools["dnf5"] = "/usr/bin/dnf5"
        with self.assertRaisesRegex(RuntimeError, "dnf5 unavailable"):
            install(self.paths, ["--hook=dnf5"])
        for args in [["--hook=bad"], ["--hook=apt", "--no-hook"], ["--with-no-such-plugin"]]:
            with self.assertRaises(ValueError):
                install(self.paths, args)
        self.assertFalse(self.paths.binary.exists())
        self.assertFalse(self.paths.record.exists())
        self.scan.assert_not_called()

    def test_dnf_default_and_disabled_plugin(self):
        self.dnf("dnf4")
        self.dnf("dnf5")
        self.assertEqual(manager.select(self.paths, "auto").backend, "dnf5")
        self.write("etc/dnf/libdnf5-plugins/actions.conf", "[main]\nenabled = false\n")
        self.assertEqual(manager.select(self.paths, "auto").backend, "manual")
        self.assertTrue(manager.select(self.paths, "dnf4").available)
        self.write("etc/dnf/dnf.conf", "[main]\nplugins=0\n")
        self.assertFalse(manager.select(self.paths, "dnf4").available)

    def test_doctor_never_loads_plugin_installer_or_package_commands(self):
        self.system("ubuntu")
        self.write("usr/local/lib/kos-caption-buttons/plugins/bad.py", "raise AssertionError")
        with mock.patch("subprocess.run", side_effect=AssertionError), \
                mock.patch.object(manager, "adapter", side_effect=AssertionError):
            self.assertEqual(doctor(self.paths, []), 0)
            self.assertEqual(doctor(self.paths, ["--hook=dnf5"]), 1)
        self.assertIn("auto -> apt", self.stdout.getvalue())
        self.assertFalse(self.paths.record.exists())
        self.assertFalse(self.hook("apt").exists())

    def test_manual_preference_survives_reinstall_and_auto_rechecks_tools(self):
        self.system("fedora")
        self.assertEqual(install(self.paths, []), 0)
        saved = read_record(self.paths)
        self.assertEqual((saved["hookMode"], saved["hookBackend"]), ("auto", "manual"))
        self.dnf("dnf5")
        install(self.paths, [])
        self.assertTrue(self.hook("dnf5").is_file())
        self.which.reset_mock()
        install(self.paths, ["--no-hook"])
        install(self.paths, [])
        self.assertEqual(read_record(self.paths)["hookMode"], "manual")
        self.which.assert_not_called()
        self.assertFalse(any(self.hook(key).exists() for key in manager.HOOKS))
        install(self.paths, ["--hook=auto"])
        self.assertTrue(self.hook("dnf5").is_file())

    def test_switching_and_removal_only_touch_owned_files(self):
        self.system("arch")
        install(self.paths, ["--thunderbird"])
        self.assertTrue(self.hook("pacman").is_file())
        local = self.write("usr/local/lib/kos-caption-buttons/plugins/extra.py", "ID='extra'")
        install(self.paths, ["--hook=apt"])
        self.assertFalse(self.hook("pacman").exists())
        self.assertTrue((self.paths.plugins / "thunderbird.py").exists())
        self.assertEqual(self.hook("apt").read_text(), apt.render())
        self.system("unknown")
        self.tools.clear()
        self.assertEqual(uninstall(self.paths), 0)
        self.assertFalse(self.hook("apt").exists())
        self.assertEqual(local.read_text(), "ID='extra'")
        self.assertFalse(self.paths.record.exists())

    def test_rejects_foreign_hook_and_detects_edits(self):
        self.system("arch")
        foreign = self.write(manager.HOOKS["apt"], "local")
        with self.assertRaisesRegex(RuntimeError, "existing hook"):
            install(self.paths, ["--hook=apt"])
        self.assertFalse(self.paths.binary.exists())
        install(self.paths, [])
        self.hook("pacman").write_text("modified")
        self.assertEqual(doctor(self.paths, []), 1)
        with self.assertRaisesRegex(RuntimeError, "modified hook"):
            uninstall(self.paths)
        self.assertEqual(foreign.read_text(), "local")
        self.assertTrue(self.paths.binary.exists())

    def test_incomplete_selected_adapter_stops_before_writes(self):
        self.system("debian")
        with mock.patch.object(apt, "prepare", None):
            with self.assertRaisesRegex(RuntimeError, "incomplete hook adapter"):
                install(self.paths, [])
        self.assertFalse(self.paths.binary.exists())
        self.assertFalse(self.paths.record.exists())
        self.assertFalse(self.hook("apt").exists())

    def test_reconfigure_from_installed_copy_preserves_local_files(self):
        self.system("debian")
        install(self.paths, [])
        extra = self.write("usr/local/lib/kos-caption-buttons/lib/private.py", "# unmanaged")
        installed = Paths(self.root, self.paths.home)
        self.assertEqual(install(installed, ["--hook=manual"]), 0)
        self.assertFalse(self.hook("apt").exists())
        self.assertEqual(uninstall(installed), 0)
        self.assertTrue(extra.is_file())

    def test_failed_hook_switch_rolls_back_previous_record_and_hook(self):
        self.system("arch")
        install(self.paths, [])
        before = self.paths.record.read_bytes()

        def write(path, *args):
            if path == self.hook("apt"):
                raise OSError("disk full")
            atomic_write(path, *args)

        with mock.patch("lib.deployment.files.atomic_write", side_effect=write):
            with self.assertRaisesRegex(OSError, "disk full"):
                install(self.paths, ["--hook=apt"])
        self.assertEqual(self.paths.record.read_bytes(), before)
        self.assertEqual(self.hook("pacman").read_text(), pacman.render())
        self.assertFalse(self.hook("apt").exists())

    def test_untrusted_record_cannot_remove_other_files(self):
        install(self.paths, ["--hook=manual"])
        record = read_record(self.paths)
        record["files"]["plugins/../../outside.py"] = "oops"
        self.paths.record.write_text(json.dumps(record))
        with self.assertRaisesRegex(ValueError, "invalid installed path"):
            uninstall(self.paths)


class TransactionTests(Host):
    def test_pacman_only_processes_matching_system_targets(self):
        self.system("arch")
        install(self.paths, [])
        name = "usr/lib/firefox/browser/omni.ja"
        target = self.archive(name)
        untouched = self.archive("opt/zen/browser/omni.ja")
        mail = self.archive("usr/lib/thunderbird/omni.ja")
        outside = self.archive("home/user/browser/omni.ja")
        (self.root / "opt/link").symlink_to(outside.parent.parent, target_is_directory=True)
        event = "\n".join([name, "/" + name, "usr/lib/thunderbird/omni.ja",
                           "opt/link/browser/omni.ja", "opt/../home/user/browser/omni.ja"])
        self.event("pacman", stdin=event)
        self.assertIn(CURRENT, target.read_bytes())
        self.assertEqual(self.stderr.getvalue().count("patched "), 1)
        for jar in (untouched, outside, mail):
            self.assertEqual(jar.read_bytes(), standard_zip(CLEAN))
        target.write_bytes(standard_zip(CLEAN))
        self.event("pacman", stdin=name)
        self.assertIn(CURRENT, target.read_bytes())
        self.assertIn("NeedsTargets", pacman.render())

    def test_empty_events_never_discover_or_load_personal_plugins(self):
        self.system("arch")
        install(self.paths, [])
        with mock.patch.object(Registry, "discover", side_effect=AssertionError):
            self.event("pacman")
            install(self.paths, ["--hook=apt"])
            self.event("apt")
            with self.assertRaisesRegex(ValueError, "inactive hook"):
                self.event("pacman")
        folder = self.root / "xdg"
        marker = self.root / "executed"
        self.write("xdg/kos/caption-buttons/plugins/user.py", f"open('{marker}', 'w').close()")
        self.archive("usr/lib/firefox/browser/omni.ja")
        install(self.paths, ["--hook=pacman"])
        with mock.patch.dict(os.environ, XDG_DATA_HOME=str(folder)), mock.patch("os.geteuid", return_value=123):
            self.event("pacman", stdin="usr/lib/firefox/browser/omni.ja")
        self.assertFalse(marker.exists())

    def test_apt_uses_only_this_transactions_unpacked_packages(self):
        self.system("debian")
        install(self.paths, [])
        name = "/usr/lib/firefox-esr/browser/omni.ja"
        target = self.archive(name)
        stream = ("VERSION 2\nAPT::Secret=private\n\n"
                  "firefox-esr 1 < 2 /tmp/firefox esr.deb\n"
                  "firefox-esr 2 = 2 **CONFIGURE**\n"
                  "other 1 > - **REMOVE**\n")
        self.event("apt-pre", stdin=stream)
        self.assertEqual(self.paths.pending.read_text(), "firefox-esr")
        result = subprocess.CompletedProcess([], 0, "/usr/bin/firefox\n" + name + "\n", "")
        with mock.patch("subprocess.run", return_value=result) as query:
            self.event("apt")
            self.event("apt")
            self.assertEqual(query.call_count, 1)
            self.assertEqual(query.call_args.args[0], ["dpkg-query", "-L", "--", "firefox-esr"])
        self.assertIn(CURRENT, target.read_bytes())
        self.assertFalse(self.paths.pending.exists())
        self.event("apt-pre", stdin=stream)
        self.event("apt-pre", stdin="VERSION 2\n\nother 1 > - **REMOVE**\n")
        self.assertFalse(self.paths.pending.exists())
        self.assertEqual(apt.render().count("|| true"), 2)

    def test_apt_unrelated_package_does_not_patch_or_scan(self):
        self.system("ubuntu")
        install(self.paths, [])
        target = self.archive("usr/lib/firefox/browser/omni.ja")
        self.event("apt-pre", stdin="VERSION 2\n\nother - < 1 /tmp/other.deb\n")
        result = subprocess.CompletedProcess([], 0, "/usr/bin/other\n", "")
        with mock.patch("subprocess.run", return_value=result), \
                mock.patch.object(Registry, "discover", side_effect=AssertionError):
            self.event("apt")
        self.assertEqual(target.read_bytes(), standard_zip(CLEAN))

    def test_both_dnf_variants_use_rpm_and_keep_stdout_empty(self):
        for name, module, prefix in (
            ("dnf4", dnf4, "firefox:in:"),
            ("dnf5", dnf5, "post_transaction:firefox:in:enabled=host-only:"),
        ):
            with self.subTest(backend=name):
                self.dnf(name)
                install(self.paths, ["--hook=" + name])
                self.assertEqual(self.hook(name).read_text(), module.render())
                self.assertTrue(module.render().startswith(prefix))
                self.assertIn("${pkg.name}" if name == "dnf5" else "${name}", module.render())
                filename = "/usr/lib64/firefox/browser/omni.ja"
                target = self.archive(filename)
                result = subprocess.CompletedProcess([], 0, filename + "\n", "")
                with mock.patch("subprocess.run", return_value=result) as query:
                    self.event(name, "firefox")
                    self.assertEqual(query.call_args.args[0], ["rpm", "-ql", "--", "firefox"])
                    self.assertIn(CURRENT, target.read_bytes())
                with self.assertRaises(ValueError):
                    self.event(name, "--eval")

    def test_unsupported_archive_is_left_intact_and_reported(self):
        self.system("arch")
        install(self.paths, [])
        target = self.write("usr/lib/firefox/browser/omni.ja", "unknown layout")
        code = runner.run(self.paths, ["pacman"], io.StringIO("usr/lib/firefox/browser/omni.ja"))
        self.assertEqual(code, 1)
        self.assertIn("failed", self.stderr.getvalue())
        self.assertEqual(target.read_text(), "unknown layout")

    def test_manual_path_requires_no_adapter_or_package_tool(self):
        target = self.archive("home/user/custom/browser/omni.ja")
        with mock.patch("subprocess.run", side_effect=AssertionError):
            self.assertEqual(selected([str(target)], Registry(self.paths)), [target])
        self.which.assert_not_called()
        self.system("arch")
        result = subprocess.CompletedProcess([], 0, "/usr/lib/firefox/browser/omni.ja\n", "")
        with mock.patch("subprocess.run", return_value=result) as query:
            self.assertEqual(list(files("pacman", ["firefox"])), [Path(result.stdout.strip())])
            self.assertEqual(query.call_args.args[0], ["pacman", "-Qlq", "--", "firefox"])


class NativeConfigTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("apt-config"), "requires APT")
    def test_apt_config_parses_both_callbacks(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "hook"
            file.write_text(apt.render())
            config = Path(directory) / "apt.conf"
            (Path(directory) / "etc/apt/apt.conf.d").mkdir(parents=True)
            config.write_text(f'Dir "{directory}/";\n')
            dump = subprocess.check_output(["apt-config", "-c", file, "dump"], text=True,
                                           env={**os.environ, "APT_CONFIG": str(config)})
            self.assertIn("kos-caption-buttons hook apt-pre || true", dump)
            self.assertIn("kos-caption-buttons hook apt || true", dump)
            self.assertIn('kos-caption-buttons::Version "2"', dump)

    def test_broken_optional_modules_do_not_disable_manual_patching_or_doctor(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(__file__).resolve().parents[1]
            root = Path(directory)
            script = root / "kos-caption-buttons"
            shutil.copyfile(source / script.name, script)
            for name in ("lib", "plugins"):
                shutil.copytree(source / name, root / name)
            for item in ("hooks/dnf4.py", "deployment/install.py"):
                (root / "lib" / item).write_text("invalid python syntax")
            jar = root / "browser/omni.ja"
            jar.parent.mkdir()
            jar.write_bytes(standard_zip(CLEAN))
            for args in (["doctor", "--hook=manual"], [jar]):
                result = subprocess.run([sys.executable, "-B", script, *args], cwd=root.parent,
                                        text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(CURRENT, jar.read_bytes())


if __name__ == "__main__":
    unittest.main()
