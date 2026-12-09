import json
import contextlib
import importlib.util
import io
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import release_artifacts as artifacts


def native_binary(platform):
    data = bytearray(128)
    if platform == "windows-x64":
        data[:2] = b"MZ"
        struct.pack_into("<I", data, 60, 64)
        data[64:68] = b"PE\0\0"
        struct.pack_into("<H", data, 68, 0x8664)
        struct.pack_into("<H", data, 88, 0x20B)
    else:
        data[:6] = b"\x7fELF\x02\x01"
        struct.pack_into("<H", data, 18, 62)
    return data


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.platform = "windows-x64" if os.name == "nt" else "linux-x64"
        self.main = "MiDot.exe" if os.name == "nt" else "MiDot"
        self.dest = self.root / "Release/MiDot"
        self.backups = self.root / "backups"

    def package(self, name, extra=None):
        root = self.root / name
        root.mkdir()
        (root / self.main).write_bytes(native_binary(self.platform))
        for filename, data in (extra or {}).items():
            target = root / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(data, encoding="utf-8")
        artifacts.seal(root, {"platform": self.platform, "entrypoint": self.main})
        return root

    def test_updates_owned_files_preserving_service_state_and_backup(self):
        self.dest.mkdir(parents=True)
        for name in artifacts.RESERVED - {".received", ".release-state", ".git"}:
            (self.dest / name).write_text("service", encoding="utf-8")
        (self.dest / ".received/old-version").mkdir(parents=True)
        (self.dest / ".received/old-version/history").write_text("preserve")
        old = self.package("old", {"obsolete.dll.txt": "old", "data/value": "one"})
        artifacts.deliver(old, self.dest, self.backups)
        new = self.package("new", {"data/value": "two"})
        backup = artifacts.deliver(new, self.dest, self.backups)
        self.assertEqual((self.dest / "data/value").read_text(), "two")
        self.assertFalse((self.dest / "obsolete.dll.txt").exists())
        self.assertEqual((backup / "obsolete.dll.txt").read_text(), "old")
        self.assertEqual((self.dest / ".received/old-version/history").read_text(), "preserve")
        self.assertEqual((self.dest / "launch-latest.cmd").read_text(), "service")
        self.assertFalse((self.dest / "publish.lock").exists())
        artifacts.deliver(new, self.dest, self.backups)  # Repeated delivery is safe.

    def test_write_failure_keeps_barrier_and_explicit_rollback_restores_old(self):
        old = self.package("old", {"data": "old"})
        artifacts.deliver(old, self.dest, self.backups)
        new = self.package("new", {"data": "new", "extra": "new"})
        copy = artifacts.shutil.copy2
        def fail(source, target, *args, **kwargs):
            if Path(source) == new / "extra":
                Path(target).write_bytes(b"partial")
                raise OSError("injected copy failure")
            return copy(source, target, *args, **kwargs)
        with patch.object(artifacts.shutil, "copy2", side_effect=fail):
            with self.assertRaises(RuntimeError):
                artifacts.deliver(new, self.dest, self.backups)
        self.assertTrue((self.dest / "publish.lock").exists())
        with self.assertRaises(FileExistsError):
            artifacts.deliver(new, self.dest, self.backups)
        artifacts.rollback(self.dest)
        self.assertEqual(artifacts.inventory(old), artifacts.inventory(self.dest))

    def test_unknown_or_changed_old_payload_is_never_deleted(self):
        package = self.package("ready")
        self.dest.mkdir(parents=True)
        (self.dest / "unknown.txt").write_text("user")
        with self.assertRaises(RuntimeError):
            artifacts.deliver(package, self.dest, self.backups)
        self.assertEqual((self.dest / "unknown.txt").read_text(), "user")

    def test_manifest_tampering_and_unsafe_names_are_rejected(self):
        root = self.package("ready")
        (root / self.main).write_bytes(b"changed")
        with self.assertRaises(ValueError):
            artifacts.validate(root)
        for name in ("../escape", "/absolute", "C:/bad", ".received/file", "a/../b", "data.tmp"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                artifacts.relative_name(name)

    def test_modified_owned_payload_and_preexisting_lock_are_preserved(self):
        package = self.package("ready", {"settings.txt": "old"})
        artifacts.deliver(package, self.dest, self.backups)
        (self.dest / "settings.txt").write_text("user edit")
        with self.assertRaises(RuntimeError):
            artifacts.deliver(package, self.dest, self.backups)
        self.assertEqual((self.dest / "settings.txt").read_text(), "user edit")
        original_barrier = (self.dest / "publish.lock").read_bytes()
        with self.assertRaises(FileExistsError):
            artifacts.deliver(package, self.dest, self.backups)
        self.assertEqual((self.dest / "publish.lock").read_bytes(), original_barrier)

    def test_rollback_first_delivery_removes_only_new_payload(self):
        package = self.package("ready", {"extra.txt": "payload"})
        copy = artifacts.shutil.copy2
        def fail(source, target, *args, **kwargs):
            if Path(source) == package / "extra.txt":
                raise OSError("first delivery interrupted")
            return copy(source, target, *args, **kwargs)
        with patch.object(artifacts.shutil, "copy2", side_effect=fail):
            with self.assertRaises(RuntimeError):
                artifacts.deliver(package, self.dest, self.backups)
        artifacts.rollback(self.dest)
        self.assertEqual(artifacts.inventory(self.dest), {})

    def test_multiple_main_programs_and_republishing_received_packages_are_rejected(self):
        root = self.package("ready")
        (root / artifacts.MANIFEST).unlink()
        second = "second.exe" if os.name == "nt" else "second"
        (root / second).write_bytes(native_binary(self.platform))
        with self.assertRaises(ValueError):
            artifacts.seal(root, {"platform": self.platform, "entrypoint": self.main})
        with self.assertRaises(ValueError):
            artifacts.deliver(self.root / "Release/MiDot/.received/version", self.dest, self.backups)

    def test_mixed_platform_and_reserved_content_are_rejected(self):
        root = self.package("ready")
        (root / artifacts.MANIFEST).unlink()
        other = "linux-x64" if self.platform == "windows-x64" else "windows-x64"
        (root / "wrong.dll").write_bytes(native_binary(other))
        with self.assertRaises(ValueError):
            artifacts.seal(root, {"platform": self.platform, "entrypoint": self.main})
        (root / "publish.lock").touch()
        with self.assertRaises(ValueError):
            artifacts.inventory(root)

    def test_symlink_is_rejected(self):
        target = self.root / "target"
        target.mkdir()
        link = self.root / "linked"
        try:
            link.symlink_to(target, target_is_directory=True)
        except OSError:
            self.skipTest("OS requires symlink privileges")
        with self.assertRaises(ValueError):
            artifacts.plain_path(link / "payload")

    def test_full_builder_stages_three_matching_targets_and_runs_template_checks(self):
        script = Path(__file__).resolve().parents[1] / "scripts/build-release.py"
        spec = importlib.util.spec_from_file_location("release_builder_test", script)
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        engine = self.root / "engine"
        (engine / "bin").mkdir(parents=True)
        custom = self.root / "customizations"
        (custom / "scripts").mkdir(parents=True)
        commit = "a" * 40
        upstream = "b" * 40
        (custom / "stack.lock.json").write_text(json.dumps({"integration": {"commit": commit, "branch": "personal/main"}, "upstream": {"commit": upstream}}))
        (custom / "release-build.json").write_text(json.dumps({"upstream_commit": upstream, "version_status": "beta3"}))
        (custom / "scripts/probe-linux-editor.gd").write_text("probe")
        windows = os.name == "nt"
        binary_platform = "windows" if windows else "linuxbsd"
        extension = ".exe" if windows else ""
        for target in ("editor", "template_debug", "template_release"):
            (engine / "bin" / f"godot.{binary_platform}.{target}.x86_64{extension}").write_bytes(native_binary(self.platform))
        if windows:
            (engine / "bin/SpoutLibrary.dll").write_bytes(native_binary(self.platform))
        for name in ("LICENSE.txt", "COPYRIGHT.txt"):
            (engine / name).write_text("license")
        def output(command, cwd=None):
            if command[0] == "git":
                return {"rev-parse": commit, "status": "", "branch": "personal/main"}[command[1]]
            return "4.8.beta3.custom_build." + commit[:9]
        commands = []
        def run(command, cwd, log, *args, **kwargs):
            commands.append(command)
            if "--export-pack" in command:
                Path(command[-1]).write_bytes(b"PCK fixture")
            if "--script" in command:
                return '{"probe":"npr_engine_api","missing":[]}'
            return "MIDOT_TEMPLATE_OK"
        argv = ["build", "--engine", str(engine), "--staging-root", str(self.root / "staging"),
                "--destination", str(self.dest), "--stage-only", "--jobs", "2"]
        printed = io.StringIO()
        with patch.object(builder, "REPOSITORY", self.root), patch.object(builder, "output", side_effect=output), patch.object(builder, "run", side_effect=run), patch.object(sys, "argv", argv), contextlib.redirect_stdout(printed):
            builder.main()
        result = json.loads(printed.getvalue().splitlines()[-1])
        package = Path(result["package"])
        self.assertIsNone(result["delivered_to"])
        self.assertFalse(self.dest.exists())
        manifest = artifacts.validate(package)
        self.assertTrue(manifest["templates"])
        self.assertFalse(manifest["reused_binaries"])
        builds = [c for c in commands if "SCons" in c]
        self.assertEqual(len(builds), 3)
        self.assertTrue(all("tests=no" in c and "-j2" in c for c in builds))
        template_runs = [c for c in commands if Path(c[0]).parent.name.startswith("run-template_")]
        self.assertEqual(len(template_runs), 2)
        for command in template_runs:
            self.assertNotIn("--main-pack", command)
            self.assertEqual(Path(command[0]).with_suffix(".pck").read_bytes(), b"PCK fixture")
            self.assertEqual(Path(command[0]).read_bytes(), native_binary(self.platform))
        with zipfile.ZipFile(package / "MiDot-export-templates.tpz") as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(archive.read("templates/version.txt"), b"4.8.beta3\n")


if __name__ == "__main__":
    unittest.main()
