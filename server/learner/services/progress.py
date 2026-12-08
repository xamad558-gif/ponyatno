"""Progress, open stations and error analysis (ФТ-5, ФТ-6, ФТ-12).

Nothing here is stored: progress is counted from ``lesson_progress`` and the
error statistics from ``attempt_answer`` every time (ТД-3). The same function
builds the error list for one student and for a teacher's group (ФТ-5).

Stations open in course order: the first lesson of the course is open, and
each next lesson opens when the previous one is completed. Between units
sits the unit test (ФТ-12): the first lesson of the next unit opens only once
the test of the previous unit is passed (see :mod:`unit_tests`). A unit with
no test questions has no test and does not hold the next one back.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ...content.models.curriculum import Lesson, Level, Topic
from ...content.services import question_bank as bank
from ...content.models.material import GrammarRule
from ...core.constants import LessonStatus, ProgressStatus, PublishStatus
from ...core.models import UserAccount
from ..models.personal import Attempt, AttemptAnswer, LessonProgress

WINDOW_DAYS = 30
MIN_ANSWERS = 5


@dataclass
class Station:
    lesson: Lesson
    topic: Topic
    level: Level


def course_order(session: Session) -> list[Station]:
    rows = session.execute(
        select(Lesson, Topic, Level)
        .join(Topic, Lesson.topic_id == Topic.id)
        .join(Level, Topic.level_code == Level.code)
        .where(Lesson.status == LessonStatus.PUBLISHED, Topic.status == PublishStatus.PUBLISHED)
        .order_by(Level.position, Topic.position, Lesson.position)
    ).all()
    return [Station(*row) for row in rows]


def _statuses(session: Session, user_id: int) -> dict[int, LessonProgress]:
    return {p.lesson_id: p for p in session.scalars(select(LessonProgress).where(LessonProgress.user_id == user_id))}


def open_lessons(stations: list[Station], progress: dict[int, LessonProgress],
                 tested: set[int] | None = None, passed: set[int] | None = None) -> set[int]:
    """``tested``: units that have a test; ``passed``: units whose test the student passed."""
    tested, passed = tested or set(), passed or set()
    opened: set[int] = set()
    previous_done = True
    previous_topic: int | None = None
    for station in stations:
        if previous_topic is not None and station.topic.id != previous_topic                 and previous_topic in tested and previous_topic not in passed:
            previous_done = False
        previous_topic = station.topic.id
        if previous_done:
            opened.add(station.lesson.id)
        row = progress.get(station.lesson.id)
        previous_done = row is not None and row.status == ProgressStatus.COMPLETED
    return opened


def _gates(session: Session, user: UserAccount) -> tuple[dict[int, int], set[int]]:
    from . import unit_tests  # local import: unit_tests reads this module's course order

    return bank.questions_per_unit(session), unit_tests.passed_units(session, user.id)


def is_open(session: Session, user: UserAccount, lesson_id: int) -> bool:
    questions, passed = _gates(session, user)
    return lesson_id in open_lessons(course_order(session), _statuses(session, user.id), set(questions), passed)


def _text(values: dict[str, str] | None, lang: str, fallback: str = "en") -> str | None:
    if not values:
        return None
    return values.get(lang) or values.get(fallback) or values.get("ru")


def course_progress(session: Session, user: UserAccount) -> dict[str, Any]:
    stations = course_order(session)
    progress = _statuses(session, user.id)
    questions, passed = _gates(session, user)
    opened = open_lessons(stations, progress, set(questions), passed)
    from . import unit_tests

    tries = unit_tests.results(session, user.id)
    levels: dict[str, dict[str, Any]] = {}
    for st in stations:
        level = levels.setdefault(st.level.code, {
            "code": st.level.code, "title": _text(st.level.title, "ru"),
            "title_explain": _text(st.level.title, user.explain_lang),
            "total": 0, "completed": 0, "topics": {},
        })
        topic = level["topics"].setdefault(st.topic.id, {
            "id": st.topic.id, "title": _text(st.topic.title, "ru"),
            "title_explain": _text(st.topic.title, user.explain_lang),
            "total": 0, "completed": 0, "lessons": [],
        })
        row = progress.get(st.lesson.id)
        status = row.status if row else ProgressStatus.NOT_STARTED
        done = status == ProgressStatus.COMPLETED
        for bucket in (level, topic):
            bucket["total"] += 1
            bucket["completed"] += done
        topic["lessons"].append({
            "id": st.lesson.id, "slug": st.lesson.slug, "position": st.lesson.position,
            "title": _text(st.lesson.title, "ru"), "status": status,
            "score": row.score if row else None, "open": st.lesson.id in opened,
        })
    out_levels = []
    for level in levels.values():
        level["topics"] = list(level["topics"].values())
        for topic in level["topics"]:
            mine = tries.get(topic["id"], {"attempts": 0, "best_score": None, "passed": False})
            count = questions.get(topic["id"], 0)
            topic["unit_test"] = {
                "exists": count > 0, "question_count": min(unit_tests.QUESTIONS, count),
                "available": count > 0 and topic["completed"] == topic["total"],
                "pass_score": unit_tests.PASS_SCORE, **mine,
            }
        out_levels.append(level)
    total = sum(lv["total"] for lv in out_levels)
    completed = sum(lv["completed"] for lv in out_levels)
    return {"total": total, "completed": completed, "levels": out_levels}


def error_stats(
    session: Session, user_ids: list[int], explain_lang: str,
    days: int = WINDOW_DAYS, min_answers: int = MIN_ANSWERS,
) -> list[dict[str, Any]]:
    """Grammar topics ranked by the share of wrong answers, one procedure for a
    student and for a group. A topic with fewer than ``min_answers`` answers is
    listed but marked as not enough data, and ranked after the others."""
    if not user_ids:
        return []
    since = datetime.now(UTC) - timedelta(days=days)
    rows = session.execute(
        select(AttemptAnswer.grammar_code, AttemptAnswer.is_correct, Attempt.lesson_id, Attempt.user_id)
        .join(Attempt, Attempt.id == AttemptAnswer.attempt_id)
        .where(
            Attempt.user_id.in_(user_ids),
            AttemptAnswer.answered_at >= since,
            AttemptAnswer.grammar_code.is_not(None),
        )
    ).all()
    answers: Counter[str] = Counter()
    wrong: Counter[str] = Counter()
    wrong_lessons: dict[str, Counter[int]] = defaultdict(Counter)
    # Who answered and who went wrong: one student's slip and a whole class's
    # confusion call for different help (a word in private, a lesson for all).
    answered_by: dict[str, set[int]] = defaultdict(set)
    wrong_by: dict[str, set[int]] = defaultdict(set)
    for code, correct, lesson_id, user_id in rows:
        answers[code] += 1
        answered_by[code].add(user_id)
        if not correct:
            wrong[code] += 1
            wrong_by[code].add(user_id)
            if lesson_id is not None:
                wrong_lessons[code][lesson_id] += 1
    if not answers:
        return []
    rules = {r.code: r for r in session.scalars(select(GrammarRule).where(GrammarRule.code.in_(answers)))}
    lesson_ids = {lid for c in wrong_lessons.values() for lid in c}
    lessons = {l.id: l for l in session.scalars(select(Lesson).where(Lesson.id.in_(lesson_ids)))} if lesson_ids else {}
    result = []
    for code, total in answers.items():
        rule = rules.get(code)
        top = wrong_lessons[code].most_common(1)
        lesson = lessons.get(top[0][0]) if top else None
        result.append({
            "grammar_code": code,
            "title": _text(rule.title, "ru") if rule else code,
            "title_explain": _text(rule.title, explain_lang) if rule else None,
            "answers": total,
            "wrong": wrong[code],
            "share": round(wrong[code] / total, 2),
            "students": len(answered_by[code]),
            "students_wrong": len(wrong_by[code]),
            "wrong_student_ids": sorted(wrong_by[code]),
            "enough_data": total >= min_answers,
            "recommended_lesson": {"id": lesson.id, "title": _text(lesson.title, "ru")} if lesson and wrong[code] else None,
        })
    result.sort(key=lambda r: (not r["enough_data"], -r["share"], -r["answers"]))
    return result


def last_activity(session: Session, user_ids: list[int]) -> dict[int, datetime]:
    if not user_ids:
        return {}
    return dict(session.execute(
        select(Attempt.user_id, func.max(Attempt.started_at)).where(Attempt.user_id.in_(user_ids)).group_by(Attempt.user_id)
    ).all())
