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
3. Persist the backup using `scripts/summary_backup.py`.
4. Update project memory and daily memory when paths are provided or inferable.
5. Reply with only the created/updated paths and a short completion note.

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
   - Examples: `laike`, `vaso`, `beango`, `mifiya`.
   - If unknown, use `general` and note that project slug was inferred.
2. Draft backup Markdown using the template in `references/backup-template.md`.
3. Save the draft to a temp file.
4. Run:

```bash
python3 <skill_dir>/scripts/summary_backup.py \
  --workspace /path/to/workspace \
  --project <slug> \
  --title "<human readable title>" \
  --content-file /tmp/backup.md \
  --project-memory memory/project_<slug>.md
```

Use `--daily-memory auto` unless the user explicitly disables daily memory.

## Output contract

Final reply should be short:

```txt
已完成總結備份。

備份檔：`...`
已更新：`...`, `...`
```

If the script blocks on a suspected secret, do not bypass it. Redact the content and re-run.
