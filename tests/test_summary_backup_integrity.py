from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKUP = ROOT / "scripts" / "summary_backup.py"
VERIFY = ROOT / "scripts" / "verify_summary_backup.py"


class SummaryBackupIntegrityTests(unittest.TestCase):
    def run_backup(self, workspace: Path, *, content: str = "# Handoff\n\n- verified content\n", extra: list[str] | None = None):
        content_path = workspace / "input.md"
        content_path.write_text(content, encoding="utf-8")
        cmd = [
            sys.executable,
            str(BACKUP),
            "--workspace",
            str(workspace),
            "--project",
            "demo",
            "--title",
            "Demo handoff",
            "--content-file",
            str(content_path),
            "--project-memory",
            "memory/project_demo.md",
        ]
        if extra:
            cmd.extend(extra)
        return subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)

    @staticmethod
    def output_path(stdout: str, key: str) -> Path:
        prefix = key + "="
        line = next(line for line in stdout.splitlines() if line.startswith(prefix))
        return Path(line.split("=", 1)[1])

    def run_verify(self, backup: Path, *extra: str):
        return subprocess.run(
            [sys.executable, str(VERIFY), str(backup), *extra],
            cwd=ROOT,
            text=True,
            capture_output=True,
        )

    def test_backup_writes_manifest_and_restore_canary_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            proc = self.run_backup(workspace)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            backup = self.output_path(proc.stdout, "backup_path")
            manifest = self.output_path(proc.stdout, "manifest_path")
            self.assertTrue(backup.is_file())
            self.assertTrue(manifest.is_file())
            data = json.loads(manifest.read_text(encoding="utf-8"))
            self.assertEqual(data["schema"], "summary-backup-manifest-v1")
            self.assertEqual(data["backup"], backup.name)
            self.assertNotIn(str(workspace), manifest.read_text(encoding="utf-8"))

            verified = self.run_verify(backup, "--restore-canary")
            self.assertEqual(verified.returncode, 0, verified.stderr)
            result = json.loads(verified.stdout)
            self.assertEqual(result["status"], "verified")
            self.assertEqual(result["restoreCanary"], "passed")
            self.assertIn("verified content", (workspace / "memory/project_demo.md").read_text(encoding="utf-8"))

    def test_backup_tamper_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            proc = self.run_backup(workspace)
            backup = self.output_path(proc.stdout, "backup_path")
            backup.write_text(backup.read_text(encoding="utf-8") + "tampered\n", encoding="utf-8")
            verified = self.run_verify(backup)
            self.assertEqual(verified.returncode, 2)
            self.assertRegex(verified.stderr, "mismatch")

    def test_manifest_tamper_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            proc = self.run_backup(workspace)
            backup = self.output_path(proc.stdout, "backup_path")
            manifest = self.output_path(proc.stdout, "manifest_path")
            data = json.loads(manifest.read_text(encoding="utf-8"))
            data["sha256"] = "0" * 64
            manifest.write_text(json.dumps(data), encoding="utf-8")
            verified = self.run_verify(backup)
            self.assertEqual(verified.returncode, 2)
            self.assertIn("sha256 mismatch", verified.stderr)

    def test_missing_manifest_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            proc = self.run_backup(workspace)
            backup = self.output_path(proc.stdout, "backup_path")
            self.output_path(proc.stdout, "manifest_path").unlink()
            verified = self.run_verify(backup)
            self.assertEqual(verified.returncode, 2)
            self.assertIn("manifest is not readable JSON", verified.stderr)

    def test_output_path_escape_is_blocked_before_backup_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "workspace"
            workspace.mkdir()
            proc = self.run_backup(workspace, extra=["--daily-memory", "../outside.md"])
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("workspace", proc.stderr)
            self.assertFalse((workspace / "records").exists())
            self.assertFalse((Path(tmp) / "outside.md").exists())

    def test_same_second_collision_keeps_both_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            first = self.run_backup(workspace, content="# First\n")
            second = self.run_backup(workspace, content="# Second\n")
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(second.returncode, 0, second.stderr)
            first_backup = self.output_path(first.stdout, "backup_path")
            second_backup = self.output_path(second.stdout, "backup_path")
            self.assertNotEqual(first_backup, second_backup)
            self.assertTrue(first_backup.is_file())
            self.assertTrue(second_backup.is_file())
            self.assertEqual(self.run_verify(first_backup).returncode, 0)
            self.assertEqual(self.run_verify(second_backup).returncode, 0)

    def test_secret_is_blocked_without_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            secret = "token: sk-" + "A" * 30 + "\n"
            proc = self.run_backup(workspace, content=secret)
            self.assertEqual(proc.returncode, 2)
            self.assertIn("possible secrets", proc.stderr)
            self.assertFalse((workspace / "records").exists())

    @unittest.skipUnless(hasattr(os, "symlink"), "symlinks unavailable")
    def test_verify_rejects_backup_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            proc = self.run_backup(workspace)
            backup = self.output_path(proc.stdout, "backup_path")
            manifest = self.output_path(proc.stdout, "manifest_path")
            link = workspace / "linked.md"
            link.symlink_to(backup)
            verified = subprocess.run(
                [sys.executable, str(VERIFY), str(link), "--manifest", str(manifest)],
                cwd=ROOT,
                text=True,
                capture_output=True,
            )
            self.assertEqual(verified.returncode, 2)
            self.assertIn("symlinks are not allowed", verified.stderr)


if __name__ == "__main__":
    unittest.main()
