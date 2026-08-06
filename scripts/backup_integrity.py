"""Shared manifest and hash helpers for summary-backup artifacts."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

SCHEMA = "summary-backup-manifest-v1"
CHUNK_SIZE = 1024 * 1024


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def default_manifest_path(backup: Path) -> Path:
    return backup.with_suffix(backup.suffix + ".manifest.json")


def build_manifest(backup: Path) -> dict[str, object]:
    return {
        "schema": SCHEMA,
        "backup": backup.name,
        "bytes": backup.stat().st_size,
        "sha256": sha256_file(backup),
    }


def write_manifest_exclusive(backup: Path) -> Path:
    manifest_path = default_manifest_path(backup)
    payload = json.dumps(build_manifest(backup), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    try:
        with manifest_path.open("x", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
    except Exception:
        # An artifact without its integrity contract is not a successful backup.
        backup.unlink(missing_ok=True)
        manifest_path.unlink(missing_ok=True)
        raise
    return manifest_path
