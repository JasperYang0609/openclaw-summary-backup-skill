#!/usr/bin/env python3
"""Deterministic summary-backup writer for OpenClaw workspaces.

Creates a timestamped backup under records/<project>/, appends index entries
(含重點摘要全文) to project memory and daily memory, and blocks likely
secrets by default.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import sys
from pathlib import Path

from backup_integrity import write_manifest_exclusive

SECRET_PATTERNS = [
    ("OpenAI/Anthropic style API key", re.compile(r"\b(?:sk-[A-Za-z0-9_-]{20,}|sk-ant-[A-Za-z0-9_-]{20,})\b")),
    ("GitHub token", re.compile(r"\b(?:gh[opsu]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("Notion token", re.compile(r"\bntn_[A-Za-z0-9_-]{20,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Slack token", re.compile(r"\bxox[bapsr]-[A-Za-z0-9-]{8,}\b")),
    ("Discord bot token", re.compile(r"\b[MNO][A-Za-z0-9_-]{23,25}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,}\b")),
    ("Telegram bot token", re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b")),
    ("Stripe live key", re.compile(r"\bsk_live_[A-Za-z0-9]{10,}\b")),
    ("URL embedded credentials", re.compile(r"[A-Za-z][A-Za-z0-9+.\-]*://[^/\s:@]+:[^@\s/]+@")),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("Private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("Password label", re.compile(r"(?i)(password|passwd|密碼)\s*[:：=]\s*\S+")),
    ("Credential label", re.compile(r"(?i)\b(api[_-]?key|token|secret|credential)\s*[:=]\s*\S+")),
    ("中文機密關鍵詞", re.compile(r"(密碼|金鑰|憑證)\s*[:：]")),
]

# 未提供 --summary-file 時，自動從 content 取前 N 行非空、非標題行作 digest
DIGEST_MAX_LINES = 12


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9\u4e00-\u9fff_-]+", "-", value)
    value = re.sub(r"-+", "-", value).strip("-")
    return value or "general"


def read_content(args: argparse.Namespace) -> str:
    if args.content_file:
        return Path(args.content_file).read_text(encoding="utf-8")
    if not sys.stdin.isatty():
        return sys.stdin.read()
    raise SystemExit("ERROR: provide --content-file or stdin")


def find_secrets(text: str):
    hits = []
    for label, pat in SECRET_PATTERNS:
        if pat.search(text):
            hits.append(label)
    return hits


def resolve_within_workspace(workspace: Path, rel: str, label: str) -> Path:
    """解析路徑並確認落在 workspace 內，否則直接報錯（寫任何檔案之前呼叫）。"""
    path = (workspace / rel).expanduser().resolve()
    if not path.is_relative_to(workspace):
        raise SystemExit(f"ERROR: {label} 必須位於 workspace 內：{rel}")
    return path


def build_digest(content: str, max_lines: int = DIGEST_MAX_LINES) -> list[str]:
    lines: list[str] = []
    for raw in content.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("<!--"):
            continue
        # 去掉原有的清單符號，避免輸出成「- - 內容」
        line = re.sub(r"^[-*+]\s+", "", line)
        lines.append(line)
        if len(lines) >= max_lines:
            break
    return lines


def append(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(text)


def append_daily(path: Path, date: str, text: str) -> None:
    """daily memory 若是新檔，先寫 # {YYYY-MM-DD} 頂層標題再 append。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists()
    with path.open("a", encoding="utf-8") as f:
        if new_file:
            f.write(f"# {date}\n")
        f.write(text)


def create_backup_file(backup_dir: Path, stem: str, text: str) -> Path:
    """以 open(path, 'x') 獨佔建檔；已存在則加序號 _2、_3 重試。"""
    backup_dir.mkdir(parents=True, exist_ok=True)
    for n in range(1, 1000):
        candidate = backup_dir / (f"{stem}.md" if n == 1 else f"{stem}_{n}.md")
        try:
            with candidate.open("x", encoding="utf-8") as f:
                f.write(text)
                f.flush()
                os.fsync(f.fileno())
        except FileExistsError:
            continue
        return candidate
    raise SystemExit(f"ERROR: 無法建立備份檔（同名檔案過多）：{backup_dir / stem}.md")


def main() -> int:
    parser = argparse.ArgumentParser(description="Create OpenClaw summary backup")
    parser.add_argument("--workspace", default=os.getcwd(), help="OpenClaw workspace path")
    parser.add_argument("--project", required=True, help="project/client slug")
    parser.add_argument("--title", default="總結備份", help="human readable title")
    parser.add_argument("--content-file", help="Markdown content file; stdin if omitted")
    parser.add_argument(
        "--summary-file",
        help="3-10 行重點摘要檔，全文會寫入 project/daily memory；未提供時自動從 content 取 digest",
    )
    parser.add_argument("--project-memory", help="workspace-relative project memory path")
    parser.add_argument("--daily-memory", default="auto", help="auto|off|workspace-relative path")
    parser.add_argument(
        "--allow-secrets",
        action="store_true",
        help="danger: disable secret scan block（另需環境變數 SUMMARY_BACKUP_ALLOW_SECRETS=1 才生效）",
    )
    args = parser.parse_args()

    workspace = Path(args.workspace).expanduser().resolve()
    project = slugify(args.project)

    content = read_content(args).strip()
    if not content:
        print("ERROR: content 為空，沒有可備份的內容", file=sys.stderr)
        return 2
    content += "\n"

    summary_text = ""
    if args.summary_file:
        summary_text = Path(args.summary_file).read_text(encoding="utf-8").strip()
        if not summary_text:
            print("ERROR: --summary-file 內容為空", file=sys.stderr)
            return 2

    hits = find_secrets(content + "\n" + summary_text)
    allow_bypass = args.allow_secrets and os.environ.get("SUMMARY_BACKUP_ALLOW_SECRETS") == "1"
    if hits and not allow_bypass:
        print("ERROR: possible secrets detected; redact before backing up:", file=sys.stderr)
        for h in hits:
            print(f"- {h}", file=sys.stderr)
        if args.allow_secrets:
            print(
                "note: --allow-secrets 需同時設定環境變數 SUMMARY_BACKUP_ALLOW_SECRETS=1 才生效",
                file=sys.stderr,
            )
        return 2

    now = dt.datetime.now().astimezone()
    date = now.strftime("%Y-%m-%d")
    stamp = now.strftime("%Y%m%d_%H%M%S")

    # 先驗證所有輸出路徑都在 workspace 內，再開始寫任何檔案
    backup_dir = resolve_within_workspace(workspace, f"records/{project}", "備份目錄")
    pm_path: Path | None = None
    if args.project_memory:
        pm_path = resolve_within_workspace(workspace, args.project_memory, "--project-memory")
    dm_path: Path | None = None
    if args.daily_memory != "off":
        daily_rel = f"memory/{date}.md" if args.daily_memory == "auto" else args.daily_memory
        dm_path = resolve_within_workspace(workspace, daily_rel, "--daily-memory")

    header = f"<!-- summary-backup generated {now.isoformat()} -->\n\n"
    backup_path = create_backup_file(backup_dir, f"{project}_summary_backup_{stamp}", header + content)
    try:
        manifest_path = write_manifest_exclusive(backup_path)
    except OSError as exc:
        print(f"ERROR: 無法建立備份完整性 manifest：{exc}", file=sys.stderr)
        return 2

    if not summary_text:
        summary_text = "\n".join(f"- {line}" for line in build_digest(content))

    index_entry = f"\n## {args.title}（{now.strftime('%Y-%m-%d %H:%M')}）\n"
    if summary_text:
        index_entry += summary_text + "\n"
    index_entry += f"- 備份檔：`{backup_path.relative_to(workspace)}`\n"

    updated: list[Path] = []
    if pm_path is not None:
        append(pm_path, index_entry)
        updated.append(pm_path)
    if dm_path is not None:
        append_daily(dm_path, date, index_entry)
        updated.append(dm_path)

    print("backup_path=" + str(backup_path))
    print("manifest_path=" + str(manifest_path))
    for p in updated:
        print("updated=" + str(p))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
