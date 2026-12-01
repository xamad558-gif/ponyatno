"""Checking an answer against ``exercise.correct`` — on the server only (Д-28).

The learner subsystem calls ``check`` when a student answers; it never trusts
a verdict sent by the browser. ``Verdict`` carries what the learner side needs
to record the answer without reading content tables itself: the grammar topic,
the word or verb form practised, the explanation for the chosen option, and a
snapshot of the question as the student saw it.

Typed answers are compared after normalising what a student cannot be blamed
for: case, surrounding spaces, the stress mark, ё written as е, and Latin
letters that look like Cyrillic ones (a keyboard left on the wrong layout).
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from ...core.constants import PublishStatus
from ..models.material import Exercise

STRESS = "́"
LOOKALIKES = str.maketrans({
    "A": "А", "B": "В", "C": "С", "E": "Е", "H": "Н", "K": "К", "M": "М", "O": "О",
    "P": "Р", "T": "Т", "X": "Х", "Y": "У",
    "a": "а", "c": "с", "e": "е", "k": "к", "o": "о", "p": "р", "x": "х", "y": "у",
})
DEFAULT_ERROR = "wrong_answer"


class UnknownExercise(Exception):
    """No published exercise with this id."""


@dataclass
class Verdict:
    exercise_id: int
    lesson_id: int | None
    is_correct: bool
    error_code: str | None
    feedback: dict[str, str] | None
    grammar_code: str | None
    lexeme_id: int | None
    verb_form_id: int | None
    answer_mode: str
    snapshot: dict[str, Any] = field(default_factory=dict)
    # Revealed after answering, so the student sees what was expected.
    expected: dict[str, Any] | None = None


def normalize(text: Any) -> str:
    if isinstance(text, list):
        text = text[0] if text else ""
    text = unicodedata.normalize("NFD", str(text)).replace(STRESS, "")
    text = unicodedata.normalize("NFC", text).translate(LOOKALIKES)
    return " ".join(text.split()).lower().replace("ё", "е")


def _feedback(entry: dict | None) -> tuple[str | None, dict[str, str] | None]:
    if not entry:
        return None, None
    texts = {k: v for k, v in entry.items() if k != "error_code" and isinstance(v, str)}
    return entry.get("error_code"), texts or None


def _choice(correct: dict, payload: dict, answer: dict) -> tuple[bool, str | None, dict | None]:
    chosen = answer.get("id")
    if chosen == correct.get("id"):
        return True, None, None
    options = {o.get("id"): o for o in payload.get("options", [])}
    code, texts = _feedback(options.get(chosen, {}).get("feedback"))
    return False, code or DEFAULT_ERROR, texts


def _blanks(correct: dict, payload: dict, answer: dict) -> tuple[bool, str | None, dict | None]:
    expected: dict[str, list[str]] = correct.get("blanks", {})
    given = answer.get("blanks") or {}
    per_blank_feedback = payload.get("feedback") or {}
    for key, variants in expected.items():
        if normalize(given.get(key, "")) not in {normalize(v) for v in variants}:
            code, texts = _feedback(per_blank_feedback.get(key))
            return False, code or "wrong_form", texts
    return True, None, None


def _text(correct: dict, payload: dict, answer: dict) -> tuple[bool, str | None, dict | None]:
    ok = normalize(answer.get("text", "")) == normalize(correct.get("text", ""))
    return ok, None if ok else "wrong_form", None


def _pairs(correct: dict, payload: dict, answer: dict) -> tuple[bool, str | None, dict | None]:
    """Match: every Russian word joined to its meaning, in any order of tapping."""
    ok = (answer.get("pairs") or {}) == correct["pairs"]
    return ok, None if ok else "wrong_pair", None


def _order(correct: dict, payload: dict, answer: dict) -> tuple[bool, str | None, dict | None]:
    """Order: the words of a sentence put in place; `also` lists other good orders."""
    given = answer.get("order") or []
    ok = given == correct["order"] or given in correct.get("also", [])
    return ok, None if ok else "wrong_order", None


def _snapshot(exercise: Exercise) -> dict[str, Any]:
    payload = exercise.payload or {}
    return {
        "kind": exercise.kind,
        "prompt_target": exercise.prompt_target,
        "prompt_explain": exercise.prompt_explain,
        "options": [{"id": o.get("id"), "text": o.get("text"), "text_explain": o.get("text_explain")}
                    for o in payload.get("options", [])],
        "text": payload.get("text"),
    }


def grade(correct: dict, payload: dict, answer: dict) -> tuple[bool, str | None, dict[str, str] | None]:
    """The verdict on one answer: (right, error code, feedback by language).

    Works on plain data, so a quiz can grade against the copy it froze when
    the paper was made, not against an exercise edited since.
    """
    payload = payload or {}
    if "blanks" in correct:
        return _blanks(correct, payload, answer)
    if "id" in correct:
        return _choice(correct, payload, answer)
    if "text" in correct:
        return _text(correct, payload, answer)
    if "pairs" in correct:
        return _pairs(correct, payload, answer)
    if "order" in correct:
        return _order(correct, payload, answer)
    ok = correct == answer
    return ok, None if ok else DEFAULT_ERROR, None


def check(session: Session, exercise_id: int, answer: dict) -> Verdict:
    exercise = session.get(Exercise, exercise_id)
    if exercise is None or exercise.status != PublishStatus.PUBLISHED:
        raise UnknownExercise(exercise_id)
    ok, code, texts = grade(exercise.correct, exercise.payload, answer)
    return Verdict(
        exercise_id=exercise.id,
        lesson_id=exercise.lesson_id,
        is_correct=ok,
        error_code=code,
        feedback=texts,
        grammar_code=exercise.grammar_code,
        lexeme_id=exercise.lexeme_id,
        verb_form_id=exercise.verb_form_id,
        answer_mode=exercise.answer_mode,
        snapshot=_snapshot(exercise),
        expected=exercise.correct,
    )
