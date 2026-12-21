---
name: summary-backup
description: Create consistent project handoff backups when the user says "總結備份", "summary backup", "backup summary", "handoff backup", or asks to preserve the current work for reset/continuation. Use this for client/project discussions that need a deterministic backup written to workspace files and memory. Never store secrets.
---

# Summary Backup

Use this skill whenever the user asks for **「總結備份」** or equivalent handoff/backup wording.

Goal: create a consistent, reusable handoff backup that survives model/session changes.

## Required behavior

1. Summarize the current work into a concise but complete handoff:
   - current goal / context
   - key decisions
   - files/artifacts/links
   - completed work
   - pending items / blockers
   - next recommended steps
2. Do **not** include secrets:
   - passwords
   - API keys
   - OAuth tokens
   - service account JSON contents
   - private keys
   - session tokens
3. Persist the backup using `scripts/summary_backup.py`; keep the emitted `.manifest.json` beside the backup.
4. Before claiming a recovery-ready artifact, run `scripts/verify_summary_backup.py <backup> --restore-canary`.
5. Update project memory and daily memory when paths are provided or inferable.
   The memory entries carry the summary text in full (backup path is only a
   link), so the memory system can see the handoff content directly.
6. Reply with only the created/updated paths and a short completion note.

## Scope boundary

This skill creates a **project/session handoff backup**, not a full OpenClaw workspace or Discord disaster-recovery backup. It does not copy every workspace file, validate channel cursors, or replace `openclaw-discord-server-backup`.

Every generated Markdown backup has a sibling `<backup>.manifest.json` containing only its filename, byte count, and SHA-256. Verify it before relying on the artifact:

```bash
python3 <skill_dir>/scripts/verify_summary_backup.py /path/to/backup.md --restore-canary
```

The restore canary copies only into an automatically removed temporary directory. It never writes into the real workspace.

## Standard file destinations

Default workspace-relative layout:

```txt
records/<client-or-project>/...backup_<YYYYMMDD_HHMMSS>.md
memory/project_<client-or-project>.md
memory/<YYYY-MM-DD>.md
```

If the project already has a known backup file or project memory file, append/update that instead of inventing a new location.

## Workflow

1. Identify project/client slug.
   - Examples: `demo-team`, `project-alpha`, `studio`, `service-desk`.
   - If unknown, use `general` and note that project slug was inferred.
2. Draft backup Markdown using the template in `references/backup-template.md`.
3. Write a 3-10 line key-point summary (goal, key decisions, next steps). The
   script writes this summary **in full** into project memory and daily
   memory; the backup file path is added only as a link.
4. Save the draft and the summary to temp files created with `mktemp` (never
   reuse a fixed path), then run the script. Delete the temp files after the
   script succeeds:

```bash
DRAFT="$(mktemp)"
SUMMARY="$(mktemp)"
# ...把備份草稿寫入 "$DRAFT"、3-10 行重點摘要寫入 "$SUMMARY"，然後：
python3 <skill_dir>/scripts/summary_backup.py \
  --workspace /path/to/workspace \
  --project <slug> \
  --title "<human readable title>" \
  --content-file "$DRAFT" \
  --summary-file "$SUMMARY" \
  --project-memory memory/project_<slug>.md
rm -f "$DRAFT" "$SUMMARY"  # 腳本成功後刪除暫存檔
```

If `--summary-file` is omitted, the script falls back to the first 12
non-empty, non-heading lines of the content as the digest — prefer providing
an explicit summary.

Use `--daily-memory auto` unless the user explicitly disables daily memory.

## Output contract

Final reply should be short:

```txt
已完成總結備份。

備份檔：`...`
Manifest：`....manifest.json`
已更新：`...`, `...`
```

If the script blocks on a suspected secret, do not bypass it. Redact the content and re-run.

## Post-run self-check

Maintainers should run this after changing the backup script or skill workflow:

```bash
python3 scripts/post_run_check.py
```

The check creates a temporary workspace backup, verifies project and daily memory were updated, confirms the summary text was persisted in memory, and verifies the secret scan blocks suspicious credentials. If it fails, treat the skill as unsafe to release until the failing condition is fixed.
