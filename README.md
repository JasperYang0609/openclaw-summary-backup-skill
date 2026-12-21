# OpenClaw Summary Backup Skill

## 客戶直接安裝 · install-2026.12.21

在要使用的 OpenClaw 工作區安裝（需 Git，工具腳本使用 Python 3）。先核對來源，以下兩行分別為安裝和檢查：

```sh
openclaw skills install git:JasperYang0609/openclaw-summary-backup-skill@install-2026.12.21
openclaw skills info summary-backup
```

`skills info` 應顯示可用且來源為目前工作區。若已有同名技能，先停下來備份原目錄與設定，再由管理員確認升級；不要強制覆蓋。Git 版不會自動追蹤新版本。

新對話可說：「請用總結備份整理這個示範專案，先確認儲存位置。」備份和同名 `.manifest.json` 必須一起保留；宣稱可復原前請要求執行隔離還原檢查。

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
