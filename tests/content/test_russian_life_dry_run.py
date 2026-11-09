"""The import dry run. No database: it must not need one, and must write nothing."""

from __future__ import annotations

import json

import pytest

from server.content.importers.russian_life import build_report, main


def word(n: int = 1, **over) -> dict:
    base = {
        "id": f"w{n:03}",
        "russian": "дом",
        "arabic": "بيت",
        "english": "house",
        "type": "noun",
        "level": "A1",
        "grammar": {"ru": {"gender": "masculine"}},
    }
    return {**base, **over}


def report(*words: dict, plan: set[str] | None = None) -> dict:
    raw = json.dumps({"contentVersion": "home-v1", "words": list(words)}).encode()
    return build_report(raw, "home.json", plan)


def test_a_clean_word_is_accepted_and_normalized():
    result = report(word(russian="  дом  "))
    assert result["summary"]["accepted"] == 1
    row = result["accepted"][0]
    assert row["ru"] == "дом"
    assert row["gender"] == "m"
    assert row["concept_slug"] == "rl-w001"


@pytest.mark.parametrize(
    "change,reason",
    [
        ({"russian": ""}, "missing_russian"),
        ({"russian": "до́м"}, "stress_mark_in_form"),
        ({"russian": "dom"}, "not_cyrillic"),
        ({"russian": "дoм"}, "not_cyrillic"),  # Latin o inside a Russian word
        ({"english": ""}, "missing_english"),
        ({"arabic": " "}, "missing_arabic"),
        ({"type": "thing"}, "unknown_part_of_speech"),
    ],
)
def test_a_bad_word_is_rejected_with_its_reason(change, reason):
    result = report(word(**change))
    assert result["summary"]["accepted"] == 0
    assert result["rejected"][0]["reason"] == reason
    assert result["summary"]["rejected_by_reason"] == {reason: 1}


def test_a_repeated_word_is_a_duplicate_of_the_first():
    result = report(word(1), word(2, russian="Дом"))
    assert result["summary"]["accepted"] == 1
    assert result["duplicates"] == [{"source_id": "w002", "ru": "Дом", "duplicate_of": "w001"}]


def test_yo_and_ye_count_as_the_same_word():
    result = report(word(1, russian="ёлка"), word(2, russian="елка"))
    assert result["summary"]["duplicates"] == 1


def test_yo_is_flagged_for_review():
    assert report(word(russian="ёлка"))["summary"]["warnings"]["contains_yo"] == 1


def test_missing_french_and_stress_are_reported():
    warnings = report(word())["summary"]["warnings"]
    assert warnings["no_french"] == 1
    assert warnings["no_stress_mark"] == 1


def test_a_noun_without_gender_is_flagged():
    assert report(word(grammar={}))["summary"]["warnings"]["no_gender"] == 1


def test_every_input_word_is_accounted_for():
    result = report(word(1), word(2), word(3, level="A2"), word(4, russian="окно"))
    summary = result["summary"]
    assert summary["total"] == summary["accepted"] + summary["rejected"] + summary["duplicates"]


def test_the_report_is_deterministic_whatever_the_input_order():
    first = report(word(1), word(2, russian="окно"))
    again = report(word(1), word(2, russian="окно"))
    assert first == again
    swapped = report(word(2, russian="окно"), word(1))
    assert swapped["accepted"] == first["accepted"]


def test_provenance_identifies_the_exact_source():
    provenance = report(word())["provenance"]
    assert provenance["source"] == "home.json"
    assert provenance["content_version"] == "home-v1"
    assert len(provenance["sha256"]) == 64


def test_media_paths_never_enter_the_rows():
    row = report(word(imagePath="assets/x.jpg", audioWordRu="assets/x.mp3"))["accepted"][0]
    assert "assets" not in json.dumps(row)


def test_the_command_writes_only_its_report(tmp_path, capsys):
    source = tmp_path / "home.json"
    source.write_text(json.dumps({"words": [word()]}), encoding="utf8")
    out = tmp_path / "report.json"
    assert main([str(source), "--out", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf8"))["summary"]["accepted"] == 1
    assert sorted(p.name for p in tmp_path.iterdir()) == ["home.json", "report.json"]
    assert '"accepted": 1' in capsys.readouterr().out


def test_the_prototype_level_does_not_reject_a_word():
    """It labels basic words such as окно A2; the course plan decides instead."""
    result = report(word(russian="окно", level="A2"))
    assert result["summary"]["accepted"] == 1
    assert result["accepted"][0]["source_level"] == "A2"


def test_without_a_plan_nothing_is_split():
    summary = report(word())["summary"]
    assert (summary["in_plan"], summary["held"]) == (None, None)


def test_a_word_used_by_a_written_lesson_is_in_plan_the_rest_is_held():
    result = report(word(1), word(2, russian="утюг", level="A2"), plan={"дом", "мама"})
    assert result["in_plan"] == ["w001"]
    assert result["held"] == ["w002"]
    assert (result["summary"]["in_plan"], result["summary"]["held"]) == (1, 1)


def test_plan_matching_ignores_stress_case_and_yo():
    result = report(word(russian="ёлка"), plan={"Е́лка"})
    assert result["in_plan"] == ["w001"]


def test_the_command_reads_the_course_map(tmp_path):
    source = tmp_path / "home.json"
    source.write_text(json.dumps({"words": [word(), word(2, russian="окно")]}), encoding="utf8")
    plan = tmp_path / "course-map.json"
    plan.write_text(json.dumps({"format": "rki-course-map/1", "words": {"дом": {}}}), encoding="utf8")
    out = tmp_path / "report.json"
    assert main([str(source), "--plan", str(plan), "--out", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf8"))["held"] == ["w002"]
