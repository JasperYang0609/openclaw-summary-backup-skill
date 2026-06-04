#!/usr/bin/env python3
"""Deterministic summary-backup writer for OpenClaw workspaces.

Creates a timestamped backup under records/<project>/, appends concise index
entries to project memory and daily memory, and blocks likely secrets by default.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import sys
from pathlib import Path

SECRET_PATTERNS = [
    ("OpenAI/Anthropic style API key", re.compile(r"\b(?:sk-[A-Za-z0-9_-]{20,}|sk-ant-[A-Za-z0-9_-]{20,})\b")),
    ("GitHub token", re.compile(r"\bgh[opsu]_[A-Za-z0-9_]{20,}\b")),
    ("Notion token", re.compile(r"\bntn_[A-Za-z0-9_-]{20,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b")),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("Private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("Password label", re.compile(r"(?i)(password|passwd|密碼)\s*[:：=]\s*\S+")),
]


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


def append(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(text)


def main() -> int:
    parser = argparse.ArgumentParser(description="Create OpenClaw summary backup")
    parser.add_argument("--workspace", default=os.getcwd(), help="OpenClaw workspace path")
    parser.add_argument("--project", required=True, help="project/client slug")
    parser.add_argument("--title", default="總結備份", help="human readable title")
    parser.add_argument("--content-file", help="Markdown content file; stdin if omitted")
    parser.add_argument("--backup-dir", help="workspace-relative backup dir; default records/<project>")
    parser.add_argument("--project-memory", help="workspace-relative project memory path")
    parser.add_argument("--daily-memory", default="auto", help="auto|off|workspace-relative path")
    parser.add_argument("--allow-secrets", action="store_true", help="danger: disable secret scan block")
    args = parser.parse_args()

    workspace = Path(args.workspace).expanduser().resolve()
    project = slugify(args.project)
    content = read_content(args).strip() + "\n"

    hits = find_secrets(content)
    if hits and not args.allow_secrets:
        print("ERROR: possible secrets detected; redact before backing up:", file=sys.stderr)
        for h in hits:
            print(f"- {h}", file=sys.stderr)
        return 2

    now = dt.datetime.now().astimezone()
    date = now.strftime("%Y-%m-%d")
    stamp = now.strftime("%Y%m%d_%H%M%S")
    backup_dir = workspace / (args.backup_dir or f"records/{project}")
    backup_path = backup_dir / f"{project}_summary_backup_{stamp}.md"
    backup_dir.mkdir(parents=True, exist_ok=True)

    header = f"<!-- summary-backup generated {now.isoformat()} -->\n\n"
    backup_path.write_text(header + content, encoding="utf-8")

    updated = [backup_path]
    index_entry = (
        f"\n## {args.title}（{now.strftime('%H:%M')}）\n"
        f"- 已建立總結備份：`{backup_path.relative_to(workspace)}`。\n"
    )

    if args.project_memory:
        pm = workspace / args.project_memory
        append(pm, index_entry)
        updated.append(pm)

    if args.daily_memory != "off":
        daily_rel = f"memory/{date}.md" if args.daily_memory == "auto" else args.daily_memory
        dm = workspace / daily_rel
        append(dm, index_entry)
        updated.append(dm)

    print("backup_path=" + str(backup_path))
    for p in updated[1:]:
        print("updated=" + str(p))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
