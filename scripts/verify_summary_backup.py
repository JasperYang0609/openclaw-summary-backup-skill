#!/usr/bin/env python3
"""Verify a summary-backup artifact and optionally perform an isolated restore canary."""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

from backup_integrity import SCHEMA, default_manifest_path, sha256_file


class VerificationError(ValueError):
    pass


def load_manifest(path: Path) -> dict[str, object]:
    if path.is_symlink():
        raise VerificationError("manifest symlinks are not allowed")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise VerificationError(f"manifest is not readable JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise VerificationError("manifest must be a JSON object")
    return data


def verify_backup(backup: Path, manifest_path: Path) -> dict[str, object]:
    if backup.is_symlink():
        raise VerificationError("backup symlinks are not allowed")
    if not backup.is_file():
        raise VerificationError("backup file is missing")
    manifest = load_manifest(manifest_path)
    if manifest.get("schema") != SCHEMA:
        raise VerificationError("unsupported manifest schema")
    if manifest.get("backup") != backup.name:
        raise VerificationError("manifest backup name does not match")

    expected_size = manifest.get("bytes")
    expected_hash = manifest.get("sha256")
    if not isinstance(expected_size, int) or expected_size < 0:
        raise VerificationError("manifest bytes must be a non-negative integer")
    if not isinstance(expected_hash, str) or len(expected_hash) != 64:
        raise VerificationError("manifest sha256 is invalid")

    actual_size = backup.stat().st_size
    actual_hash = sha256_file(backup)
    if actual_size != expected_size:
        raise VerificationError(f"size mismatch: expected {expected_size}, got {actual_size}")
    if actual_hash != expected_hash:
        raise VerificationError("sha256 mismatch")
    return {"bytes": actual_size, "sha256": actual_hash}


def restore_canary(backup: Path, expected: dict[str, object]) -> None:
    with tempfile.TemporaryDirectory(prefix="summary-backup-canary-") as tmp:
        restored = Path(tmp) / backup.name
        shutil.copyfile(backup, restored)
        if restored.stat().st_size != expected["bytes"]:
            raise VerificationError("restore canary size mismatch")
        if sha256_file(restored) != expected["sha256"]:
            raise VerificationError("restore canary sha256 mismatch")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify a summary-backup artifact")
    parser.add_argument("backup", help="path to the generated Markdown backup")
    parser.add_argument("--manifest", help="manifest path; defaults to <backup>.manifest.json")
    parser.add_argument(
        "--restore-canary",
        action="store_true",
        help="copy into a temporary directory and verify exact restored bytes",
    )
    args = parser.parse_args()

    # Keep the lexical path so a caller cannot hide a symlink through resolve().
    backup = Path(args.backup).expanduser().absolute()
    manifest_path = (
        Path(args.manifest).expanduser().absolute()
        if args.manifest
        else default_manifest_path(backup)
    )
    try:
        result = verify_backup(backup, manifest_path)
        if args.restore_canary:
            restore_canary(backup, result)
    except VerificationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    print(
        json.dumps(
            {
                "status": "verified",
                "backup": str(backup),
                "manifest": str(manifest_path),
                "bytes": result["bytes"],
                "sha256": result["sha256"],
                "restoreCanary": "passed" if args.restore_canary else "not-run",
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
