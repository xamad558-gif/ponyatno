"""Dry run of the Russian Life vocabulary import. It reads a file and writes nothing.

    python -m server.content.importers.russian_life path/to/home.json         --plan course-map.json --out report.json

The source path is an argument, so nothing here depends on the legacy project.
Only text is read: images, audio and application code are not touched. The same
input always gives the same report, which is why it holds no timestamp.

Д-33: this material is supplementary, used when the course reaches it. The
prototype's own level labels are not trusted (it calls окно and книга A2): a
word's level comes from the course plan. With ``--plan`` every valid word is
either ``in_plan`` (a written lesson uses it) or ``held`` (kept for a later
lesson). Without a plan the split is not made.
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
        "source_level": level or None,
    }
    return row, None, warnings


def plan_key(word: str) -> str:
    """The course map's key: lowercase, ё read as е, stress marks removed."""
    return word.replace(STRESS, "").lower().replace("ё", "е")


def build_report(raw: bytes, source_name: str, plan: set[str] | None = None) -> dict:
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

    in_plan: list[str] | None = None
    held: list[str] | None = None
    if plan is not None:
        keys = {plan_key(p) for p in plan}
        in_plan = sorted(str(r["source_id"]) for r in accepted if plan_key(r["ru"]) in keys)
        held = sorted(str(r["source_id"]) for r in accepted if plan_key(r["ru"]) not in keys)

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
            "in_plan": None if in_plan is None else len(in_plan),
            "held": None if held is None else len(held),
            "rejected_by_reason": dict(sorted(Counter(r["reason"] for r in rejected).items())),
            "warnings": dict(sorted(warnings.items())),
        },
        "accepted": by_id(accepted),
        "rejected": by_id(rejected),
        "duplicates": by_id(duplicates),
        "in_plan": in_plan,
        "held": held,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", type=Path)
    parser.add_argument("--plan", type=Path, help="course-map.json: words used by written lessons")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)

    plan = None
    if args.plan:
        plan = set(json.loads(args.plan.read_text(encoding="utf8")).get("words", {}))
    report = build_report(args.source.read_bytes(), args.source.name, plan)
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf8")
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
