#!/usr/bin/env python3
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "summary_backup.py"
VERIFY = ROOT / "scripts" / "verify_summary_backup.py"


def run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd or ROOT, text=True, capture_output=True)


def main() -> int:
    results: list[tuple[str, bool, str]] = []

    def record(name: str, ok: bool, detail: str = "") -> None:
        results.append((name, ok, detail))

    record("required files exist", SCRIPT.exists() and VERIFY.exists() and (ROOT / "scripts/backup_integrity.py").exists() and (ROOT / "SKILL.md").exists() and (ROOT / "references/backup-template.md").exists())

    with tempfile.TemporaryDirectory() as tmp:
        workspace = Path(tmp)
        content = workspace / "content.md"
        summary = workspace / "summary.md"
        content.write_text("# Demo Backup\n\n- Goal: verify summary backup post-run check.\n- Result: deterministic smoke.\n", encoding="utf-8")
        summary.write_text("- verified deterministic backup creation\n- verified memory append\n", encoding="utf-8")
        proc = run(
            [
                sys.executable,
                str(SCRIPT),
                "--workspace",
                str(workspace),
                "--project",
                "postrun",
                "--title",
                "Post-run smoke",
                "--content-file",
                str(content),
                "--summary-file",
                str(summary),
                "--project-memory",
                "memory/project_postrun.md",
            ]
        )
        ok = proc.returncode == 0
        record("backup command succeeds", ok, (proc.stderr or proc.stdout).strip()[-1200:])
        backup_lines = [line for line in proc.stdout.splitlines() if line.startswith("backup_path=")]
        manifest_lines = [line for line in proc.stdout.splitlines() if line.startswith("manifest_path=")]
        backup_path = Path(backup_lines[0].split("=", 1)[1]) if backup_lines else None
        manifest_path = Path(manifest_lines[0].split("=", 1)[1]) if manifest_lines else None
        record("backup file created", bool(backup_path and backup_path.exists()))
        record("integrity manifest created", bool(manifest_path and manifest_path.exists()))
        if backup_path:
            verify = run([sys.executable, str(VERIFY), str(backup_path), "--restore-canary"])
            record("verify and restore canary", verify.returncode == 0, (verify.stderr or verify.stdout).strip()[-1200:])
        project_memory = workspace / "memory/project_postrun.md"
        daily_memory = workspace / "memory"
        record("memory files updated", project_memory.exists() and any(daily_memory.glob("20*.md")))
        if project_memory.exists():
            record("summary text persisted", "verified deterministic backup creation" in project_memory.read_text(encoding="utf-8"))

        secret_content = workspace / "secret.md"
        secret_content.write_text("token: sk-" + "A" * 30 + "\n", encoding="utf-8")
        blocked = run(
            [
                sys.executable,
                str(SCRIPT),
                "--workspace",
                str(workspace),
                "--project",
                "postrun",
                "--title",
                "Secret smoke",
                "--content-file",
                str(secret_content),
            ]
        )
        record("secret scan blocks", blocked.returncode == 2 and "possible secrets" in blocked.stderr, (blocked.stderr or blocked.stdout).strip())

    tests = run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"])
    record("unittest suite", tests.returncode == 0 and "Ran 8 tests" in (tests.stderr + tests.stdout), (tests.stderr or tests.stdout).strip()[-1200:])

    failed = [row for row in results if not row[1]]
    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'} {name}{' - ' + detail if detail and not ok else ''}")
    if failed:
        print(f"post-run check failed: {len(failed)} issue(s)", file=sys.stderr)
        return 1
    print("post-run check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
