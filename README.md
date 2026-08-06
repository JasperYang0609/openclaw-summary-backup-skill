# OpenClaw Summary Backup Skill

Deterministic handoff backups for OpenClaw project/session continuity.

## Guarantees

- blocks common secret/token formats before writing;
- confines generated records and memory indexes to the selected workspace;
- uses exclusive filenames so same-second runs never overwrite each other;
- emits a sibling SHA-256 manifest for every Markdown backup;
- supports an isolated restore canary that never writes into the real workspace.

## Usage

Follow `SKILL.md`. Maintainer verification:

```bash
python3 scripts/post_run_check.py
```

Verify one artifact:

```bash
python3 scripts/verify_summary_backup.py /path/to/backup.md --restore-canary
```

## Scope

This is a handoff-backup skill. It is **not** a full workspace or Discord disaster-recovery system. Use `openclaw-discord-server-backup` for deterministic core-workspace snapshots, Discord cursor state, and broader recovery.
