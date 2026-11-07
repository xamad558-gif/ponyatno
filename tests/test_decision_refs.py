"""Every decision number mentioned in the repository must exist in DECISIONS.md.

Decision numbers were shifted once (03.11.2026: Д-32…Д-40 of package 002
became Д-34…Д-42) because two files used the same numbers for different
decisions. This test makes the next such collision fail loudly instead of
being noticed by a reader.

No database needed.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DECISIONS = ROOT / "docs" / "decisions" / "DECISIONS.md"

HEADING = re.compile(r"^\*\*Д-(\d{2})\.", re.MULTILINE)
REFERENCE = re.compile(r"Д-(\d{2})")
SCANNED = {".md", ".py", ".sql", ".ini", ".toml", ".yml", ".yaml"}
SKIP_DIRS = {
    ".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache",
    "_import", "reports", "tmp",
}


def _headings() -> list[str]:
    return HEADING.findall(DECISIONS.read_text(encoding="utf-8"))


def _files():
    for path in ROOT.rglob("*"):
        if path.suffix not in SCANNED or not path.is_file():
            continue
        if SKIP_DIRS.intersection(path.relative_to(ROOT).parts):
            continue
        yield path


def test_decision_numbers_are_unique():
    numbers = _headings()
    duplicates = sorted({n for n in numbers if numbers.count(n) > 1})
    assert not duplicates, f"Д-номера объявлены дважды: {duplicates}"


def test_every_reference_points_to_an_existing_decision():
    known = set(_headings())
    missing = []
    for path in _files():
        text = path.read_text(encoding="utf-8", errors="ignore")
        for lineno, line in enumerate(text.splitlines(), 1):
            for number in REFERENCE.findall(line):
                if number not in known:
                    missing.append(f"{path.relative_to(ROOT)}:{lineno}: Д-{number}")
    assert not missing, "Ссылки на несуществующие решения:\n" + "\n".join(missing)
