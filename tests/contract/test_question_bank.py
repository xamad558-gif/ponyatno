"""The question bank a teacher builds tests and word lists from."""

from __future__ import annotations

import os
import subprocess
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from _safety import safe_test_dsn
from server.content.api import v1
from server.content.models.material import Exercise
from server.content.seed import seed
from server.content.services import question_bank as bank
from server.core.db import get_session
from server.core.errors import install_error_handlers
from server.core.settings import Settings, get_settings

DSN = safe_test_dsn()
SECRET = "s" * 40


@pytest.fixture(scope="module")
def engine():
    subprocess.run(["alembic", "upgrade", "head"], check=True, capture_output=True,
                   env={**os.environ, "DATABASE_URL": DSN})
    eng = create_engine(DSN, future=True)
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine):
    with engine.connect() as conn:
        trans = conn.begin()
        yield conn
        trans.rollback()


@pytest.fixture
def session(db):
    with Session(bind=db, join_transaction_mode="create_savepoint") as s:
        yield s


@pytest.fixture
def seeded(session):
    result = seed(session)
    session.flush()
    return result


@pytest.fixture
def client(db):
    app = FastAPI()
    install_error_handlers(app)
    app.include_router(v1)

    def provide():
        with Session(bind=db, join_transaction_mode="create_savepoint") as s:
            yield s

    app.dependency_overrides[get_session] = provide
    app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None, database_url=DSN, jwt_secret=SECRET)
    return TestClient(app, raise_server_exceptions=False)


def signed_in(db, role: str, explain: str = "ru") -> dict:
    user = db.execute(text(
        "INSERT INTO user_account (email, password_hash, full_name, role, native_lang, ui_lang, explain_lang) "
        "VALUES (:e, 'x', 'U', :r, 'ru', 'ru', :x) RETURNING id"
    ), {"e": f"{role}-{explain}@x.org", "r": role, "x": explain}).scalar_one()
    token = jwt.encode({"sub": str(user), "exp": datetime.now(UTC) + timedelta(minutes=5)}, SECRET, "HS256")
    return {"Authorization": f"Bearer {token}"}


def test_a_teacher_sees_what_work_can_be_set_from(client, db, seeded):
    body = client.get("/api/v1/content/bank", headers=signed_in(db, "teacher")).json()
    lessons = {lesson["id"]: lesson for lesson in body["lessons"]}
    first = lessons[seeded.lessons["bukvy_1"]]
    assert first["questions"] > 0 and first["words"] > 0
    assert first["title"] and first["topic"]
    assert {"phon_letters", "phon_y_i", "phon_voiced"} <= {g["code"] for g in body["grammar"]}
    assert all(g["questions"] > 0 for g in body["grammar"])


def test_a_student_or_a_stranger_does_not_read_the_bank(client, db, seeded):
    assert client.get("/api/v1/content/bank", headers=signed_in(db, "student", "ar")).status_code == 403
    assert client.get("/api/v1/content/bank").status_code == 401


def test_the_same_seed_gives_the_same_paper(session, seeded):
    first = bank.pick(session, grammar_code="phon_letters", count=5, seed=42)
    again = bank.pick(session, grammar_code="phon_letters", count=5, seed=42)
    other = bank.pick(session, grammar_code="phon_letters", count=5, seed=7)
    assert [q.exercise_id for q in first] == [q.exercise_id for q in again]
    assert len(first) == 5 and len({q.exercise_id for q in first}) == 5
    assert [q.exercise_id for q in first] != [q.exercise_id for q in other]
    assert {q.grammar_code for q in first} == {"phon_letters"}


def test_only_kinds_that_need_no_media_go_into_a_test(session, seeded):
    questions = bank.pick(session, lesson_id=seeded.lessons["bukvy_1"], count=50, seed=1)
    assert questions and {q.kind for q in questions} <= set(bank.BANK_KINDS)


def test_an_unknown_topic_is_an_empty_bank(session, seeded):
    with pytest.raises(bank.EmptyBank):
        bank.pick(session, grammar_code="no_such_rule", count=3, seed=1)


def test_a_frozen_question_keeps_its_answer_after_the_exercise_changes(session, seeded):
    question = next(q for q in bank.pick(session, grammar_code="phon_letters", count=50, seed=3)
                    if "id" in q.correct)
    right = question.correct["id"]
    exercise = session.get(Exercise, question.exercise_id)
    exercise.correct = {"id": "zzz"}
    session.flush()
    assert bank.grade_frozen(question.grading, question.correct, {"id": right})[0] is True
    wrong = next(o["id"] for o in question.prompt["options"] if o["id"] != right)
    ok, code, feedback = bank.grade_frozen(question.grading, question.correct, {"id": wrong})
    assert ok is False and code


def test_a_frozen_prompt_is_shown_in_the_student_language_without_the_answer(session, seeded):
    question = next(q for q in bank.pick(session, grammar_code="phon_letters", count=50, seed=3)
                    if any(o.get("text_explain") for o in q.prompt["options"]))
    shown = bank.localize(question.prompt, "fr", "en")
    assert shown["prompt_explain"] and "correct" not in shown
    assert all(o["text_explain"] is None or not any("؀" <= ch <= "ۿ" for ch in o["text_explain"])
               for o in shown["options"])


def test_the_words_of_a_lesson_are_russian_and_carry_their_meaning(session, seeded):
    ids = bank.lesson_words(session, seeded.lessons["bukvy_1"])
    assert ids
    words = bank.words(session, ids, "fr", "en")
    assert all(w["lang"] == "ru" for w in words.values())
    assert all(w["meaning"] for w in words.values())
    assert all(bank.is_russian_word(session, i) for i in ids)


def test_a_unit_test_draws_from_every_lesson_of_the_unit(session, seeded):
    unit = session.execute(text("SELECT topic_id FROM lesson WHERE slug = 'bukvy_1'")).scalar_one()
    counts = bank.questions_per_unit(session)
    assert counts[unit] > 0
    questions = bank.pick(session, topic_id=unit, count=counts[unit], seed=9)
    lessons = set(session.execute(
        text("SELECT DISTINCT lesson_id FROM exercise WHERE id = ANY(:ids)"),
        {"ids": [q.exercise_id for q in questions]},
    ).scalars())
    assert len(lessons) == 7                      # bukvy_1 … bukvy_povtorenie
    assert bank.unit_title(session, unit)
    assert bank.unit_title(session, 10**9) is None


def test_a_paper_does_not_keep_the_right_answer_first(session, seeded):
    questions = [q for q in bank.pick(session, grammar_code="phon_letters", count=50, seed=21)
                 if len(q.prompt["options"]) > 1 and "id" in q.correct]
    first = sum(q.prompt["options"][0]["id"] == q.correct["id"] for q in questions)
    assert first < len(questions)          # authored order puts it first far more often
    again = bank.pick(session, grammar_code="phon_letters", count=50, seed=21)
    by_id = {q.exercise_id: q for q in again}
    assert all(by_id[q.exercise_id].prompt["options"] == q.prompt["options"] for q in questions)  # same seed, same order
    for q in questions:
        assert sorted(o["id"] for o in q.prompt["options"]) == sorted(o["id"] for o in q.grading["options"])


def test_a_dialogue_question_keeps_its_picture_in_a_test(session, seeded):
    # «Кто там?» has a different answer in each lesson of the unit: only the
    # picture tells the student which scene the question is about.
    unit = session.execute(text("SELECT topic_id FROM lesson WHERE slug = 'bukvy_1'")).scalar_one()
    questions = bank.pick(session, topic_id=unit, count=bank.questions_per_unit(session)[unit], seed=4)
    pictured = session.execute(text("SELECT id FROM exercise WHERE image_id IS NOT NULL")).scalars().all()
    with_image = [q for q in questions if q.exercise_id in set(pictured)]
    assert with_image
    assert all(q.prompt["image"] for q in with_image)
    assert all(q.prompt["image"] is None for q in questions if q.exercise_id not in set(pictured))
    shown = bank.localize(with_image[0].prompt, "ar", "en")
    assert shown["image"]["url"].startswith("/media/img_") or shown["image"]["url"].startswith("http")
    assert shown["image"]["alt_explain"]
    assert "key" not in shown["image"]                 # the storage key never leaves the server
    assert bank.localize({**with_image[0].prompt, "image": None}, "ar", "en")["image"] is None


def test_a_teacher_picks_lessons_in_course_order(session, seeded):
    """Topic positions restart in every level, so a later level's first topic
    must not slip in among the first level's lessons."""
    from sqlalchemy import select

    from server.content.models.curriculum import Level

    rank = {code: pos for code, pos in session.execute(select(Level.code, Level.position))}
    levels = [lesson["level"] for lesson in bank.overview(session, "ar", "en")["lessons"]]
    assert len(set(levels)) > 1, "the seed should span more than one level"
    assert [rank[code] for code in levels] == sorted(rank[code] for code in levels)
