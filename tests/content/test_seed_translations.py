"""Every text of the course's lessons exists in all three explanation languages.

A missing translation does not break the lesson: the server falls back to
English and declares it (Д-37). That is right for content still in progress,
but the lessons shipped with the platform must not make a French or Arabic
student read English. This check needs no database.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

SEED = Path(__file__).resolve().parents[2] / "server" / "content" / "seed_data"
LESSONS = sorted(SEED.glob("bukvy_*.json"))
EXPLAIN = ("ar", "en", "fr")
CYRILLIC = re.compile("[А-Яа-яЁё]")


def gaps(node, path="") -> list[str]:
    found = []
    if isinstance(node, dict):
        if "lat" in node:
            return []  # a transliteration: Latin script serves English and French
        present = [lang for lang in EXPLAIN if node.get(lang)]
        if present and len(present) < len(EXPLAIN):
            found.append(f"{path}: has {present}")
        for key, value in node.items():
            found += gaps(value, f"{path}/{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            found += gaps(value, f"{path}[{index}]")
    return found


@pytest.mark.parametrize("path", LESSONS, ids=lambda p: p.stem)
def test_every_text_has_all_three_languages(path):
    lesson = json.loads(path.read_text(encoding="utf-8"))
    assert set(lesson["lesson"]["explain_langs"]) >= set(EXPLAIN)
    assert gaps(lesson) == []


@pytest.mark.parametrize("path", LESSONS, ids=lambda p: p.stem)
def test_an_option_is_russian_or_given_in_every_language(path):
    lesson = json.loads(path.read_text(encoding="utf-8"))
    for exercise in lesson["exercises"]:
        for option in exercise.get("payload", {}).get("options", []):
            if "text" in option:
                # A plain text option is shown to everyone, so it must be Russian.
                assert CYRILLIC.search(option["text"]), (exercise["slug"], option)
            else:
                assert set(option["text_explain"]) >= set(EXPLAIN), (exercise["slug"], option)


def test_the_check_sees_a_missing_language():
    assert gaps({"title": {"ar": "س", "en": "x"}}) == ["/title: has ['ar', 'en']"]
    assert gaps({"transliteration": {"lat": "mama", "ar": "ماما"}}) == []
