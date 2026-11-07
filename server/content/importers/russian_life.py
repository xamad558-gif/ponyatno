"""Dry run of the Russian Life vocabulary import. It reads a file and writes nothing.

    python -m server.content.importers.russian_life path/to/home.json --out report.json

The source path is an argument, so nothing here depends on the legacy project.
Only text is read: images, audio and application code are not touched. The same
input always gives the same report, which is why it holds no timestamp.

Д-33: this material is supplementary. Д-31: A2 and above are outside V1.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

from ...core.constants import PartOfSpeech

CYRILLIC = re.compile(r"^[А-Яа-яЁё]+(?:[ -][А-Яа-яЁё]+)*$")
STRESS = "́"
LEVELS_IN_SCOPE = {"A1"}
GENDERS = {"masculine": "m", "feminine": "f", "neuter": "n"}
POS_VALUES = {pos.value for pos in PartOfSpeech}


def normalize(text: object) -> str:
    if not isinstance(text, str):
        return ""
    return " ".join(unicodedata.normalize("NFC", text).split())


def check(word: dict) -> tuple[dict | None, str | None, list[str]]:
    """Return the normalized row, or the reason it is rejected, plus warnings."""
    russian = normalize(word.get("russian"))
    arabic = normalize(word.get("arabic"))
    english = normalize(word.get("english"))
    pos = normalize(word.get("type"))
    level = normalize(word.get("level")).upper()

    if not russian:
        return None, "missing_russian", []
    if STRESS in russian:
        return None, "stress_mark_in_form", []
    if not CYRILLIC.match(russian):
        return None, "not_cyrillic", []
    if not english:
        return None, "missing_english", []
    if not arabic:
        return None, "missing_arabic", []
    if pos not in POS_VALUES:
        return None, "unknown_part_of_speech", []
    if level not in LEVELS_IN_SCOPE:
        return None, "level_out_of_scope", []

    warnings = ["no_french", "no_stress_mark"]
    if "ё" in russian.lower():
        warnings.append("contains_yo")

    grammar = (word.get("grammar") or {}).get("ru") or {}
    gender = GENDERS.get(grammar.get("gender"))
    if pos == "noun" and gender is None:
        warnings.append("no_gender")

    row = {
        "source_id": word.get("id"),
        "concept_slug": f"rl-{word.get('id')}",
        "ru": russian,
        "ar": arabic,
        "en": english,
        "pos": pos,
        "gender": gender,
        "level": level,
    }
    return row, None, warnings


def build_report(raw: bytes, source_name: str) -> dict:
    data = json.loads(raw.decode("utf8"))
    accepted: list[dict] = []
    rejected: list[dict] = []
    duplicates: list[dict] = []
    warnings: Counter[str] = Counter()
    seen: dict[str, str] = {}

    for word in data.get("words", []):
        row, reason, notes = check(word)
        if row is None:
            rejected.append(
                {"source_id": word.get("id"), "ru": word.get("russian"), "reason": reason}
            )
            continue
        key = row["ru"].lower().replace("ё", "е")
        if key in seen:
            duplicates.append(
                {"source_id": row["source_id"], "ru": row["ru"], "duplicate_of": seen[key]}
            )
            continue
        seen[key] = row["source_id"]
        accepted.append(row)
        warnings.update(notes)

    def by_id(rows: list[dict]) -> list[dict]:
        return sorted(rows, key=lambda r: str(r["source_id"]))

    return {
        "provenance": {
            "source": source_name,
            "content_version": data.get("contentVersion"),
            "sha256": hashlib.sha256(raw).hexdigest(),
        },
        "summary": {
            "total": len(data.get("words", [])),
            "accepted": len(accepted),
            "rejected": len(rejected),
            "duplicates": len(duplicates),
            "rejected_by_reason": dict(sorted(Counter(r["reason"] for r in rejected).items())),
            "warnings": dict(sorted(warnings.items())),
        },
        "accepted": by_id(accepted),
        "rejected": by_id(rejected),
        "duplicates": by_id(duplicates),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)

    report = build_report(args.source.read_bytes(), args.source.name)
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf8")
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
