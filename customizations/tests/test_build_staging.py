import importlib.util
import json
from pathlib import Path
import time
import unittest
from unittest.mock import patch

from test_release_artifacts import ReleaseTests, artifacts

spec = importlib.util.spec_from_file_location("cleaner", Path(__file__).resolve().parents[1] / "scripts/clean-build-staging.py")
cleaner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cleaner)


class StagingTests(unittest.TestCase):
    setUp = ReleaseTests.setUp
    package = ReleaseTests.package

    def stage(self, name, status="ready", age=10):
        stage = self.root / "staging" / name
        stage.mkdir(parents=True)
        self.package(str(stage / "package"))
        (stage / "midot-stage.json").write_text(json.dumps({
            "schema": 1, "status": status, "completed": time.time() - age * 86400}), encoding="utf-8")
        return stage

    def test_preview_keep_count_age_and_apply(self):
        oldest = self.stage("oldest", age=20)
        retained = self.stage("retained", age=10)
        recent = self.stage("recent", age=1)
        root = oldest.parent
        preview = cleaner.clean(root, keep=2)
        self.assertEqual(sum(row["action"] == "would-remove" for row in preview), 1)
        self.assertTrue(oldest.exists())
        cleaner.clean(root, keep=2, apply=True)
        self.assertFalse(oldest.exists())
        self.assertTrue(retained.exists() and recent.exists())

    def test_active_failed_unknown_and_backups_are_preserved(self):
        active = self.stage("active", "building")
        pending = self.stage("pending", "pending")
        locked = self.stage("locked")
        (locked / ".stage-use").mkdir()
        backup = self.stage("delivery-backups")
        unknown = active.parent / "unknown"
        unknown.mkdir()
        cleaner.clean(active.parent, keep=1, days=0, apply=True)
        for path in (active, pending, locked, backup, unknown):
            self.assertTrue(path.exists())

    def test_pending_destination_and_changed_payload_are_preserved(self):
        blocked = self.stage("blocked")
        marker = blocked / "midot-stage.json"
        state = json.loads(marker.read_text())
        self.dest.mkdir(parents=True)
        (self.dest / "publish.lock").touch()
        state["destination"] = str(self.dest)
        marker.write_text(json.dumps(state))
        changed = self.stage("changed")
        (changed / "package" / self.main).write_bytes(b"modified")
        self.stage("latest", age=0)
        cleaner.clean(blocked.parent, keep=1, days=0, apply=True)
        self.assertTrue(blocked.exists() and changed.exists())

    def test_delivery_failure_protects_stage_after_rollback(self):
        stage = self.stage("failure")
        with patch.object(artifacts, "_deliver", side_effect=RuntimeError("failure")):
            with self.assertRaises(RuntimeError):
                artifacts.deliver(stage / "package", self.dest, self.backups)
        self.assertEqual(json.loads((stage / "midot-stage.json").read_text())["status"], "pending")
        self.assertFalse((stage / ".stage-use").exists())
        cleaner.clean(stage.parent, keep=1, days=0, apply=True)
        self.assertTrue(stage.exists())

    def test_delivery_and_cleanup_share_mutex(self):
        stage = self.stage("locked")
        with artifacts.stage_guard(stage):
            with self.assertRaises(FileExistsError):
                artifacts.deliver(stage / "package", self.dest, self.backups)
        artifacts.deliver(stage / "package", self.dest, self.backups)
        self.assertEqual(json.loads((stage / "midot-stage.json").read_text())["status"], "delivered")

    def test_nested_link_and_unsafe_root_are_rejected(self):
        stage = self.stage("linked")
        target = self.root / "outside"
        target.mkdir()
        try:
            (stage / "linked").symlink_to(target, target_is_directory=True)
        except OSError:
            self.skipTest("OS requires symlink privileges")
        self.stage("latest", age=0)
        cleaner.clean(stage.parent, keep=1, days=0, apply=True)
        self.assertTrue(stage.exists() and target.exists())
        with self.assertRaises(ValueError):
            cleaner.clean(self.dest, apply=True)


if __name__ == "__main__":
    unittest.main(defaultTest="StagingTests")
