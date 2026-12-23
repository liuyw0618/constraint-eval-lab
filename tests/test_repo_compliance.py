"""Repository compliance gate: English-only GitHub tree & civilian-only domain."""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CJK_PATTERN = re.compile(r"[\u4e00-\u9fff]")

IGNORED_DIRS = {
    ".git",
    ".pytest_cache",
    "__pycache__",
    "local_zh",
    ".venv",
    "venv",
    "dist",
    "build",
}

TEXT_EXTENSIONS = {
    ".py",
    ".md",
    ".json",
    ".jsonl",
    ".csv",
    ".tex",
    ".html",
    ".toml",
    ".txt",
    ".yml",
    ".yaml",
    ".example",
}

CIVILIAN_CHECK_DIRS = {
    "tasks",
    "checker",
    "runners",
    "reports",
    "paper13",
    "anac_scml",
    "content",
    "portfolio",
}

PROHIBITED_DOMAIN_PATTERN = re.compile(
    r"\b(military|wargame|warfare|pursuit-evasion|usv|unmanned\s+surface|combat|defense\s+contractor)\b",
    flags=re.IGNORECASE,
)


def _iter_tracked_text_files() -> list[Path]:
    files: list[Path] = []
    for path in REPO_ROOT.rglob("*"):
        if any(part in IGNORED_DIRS for part in path.parts):
            continue
        if path.is_file() and (path.suffix.lower() in TEXT_EXTENSIONS or path.name == ".gitignore"):
            files.append(path)
    return files


def test_no_cjk_characters_in_github_tracked_files() -> None:
    offenders: list[str] = []
    for path in _iter_tracked_text_files():
        text = path.read_text(encoding="utf-8", errors="ignore")
        if CJK_PATTERN.search(text):
            offenders.append(str(path.relative_to(REPO_ROOT)))
    assert not offenders, f"Found CJK characters in repository files: {offenders}"


def test_no_prohibited_non_civilian_terms_in_domain_directories() -> None:
    offenders: list[str] = []
    for path in _iter_tracked_text_files():
        rel = path.relative_to(REPO_ROOT)
        if rel.parts and rel.parts[0] in CIVILIAN_CHECK_DIRS:
            text = path.read_text(encoding="utf-8", errors="ignore")
            match = PROHIBITED_DOMAIN_PATTERN.search(text)
            if match:
                offenders.append(f"{rel} ({match.group(0)})")
    assert not offenders, f"Found non-civilian terminology: {offenders}"
