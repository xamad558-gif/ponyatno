"""The seeded lesson, read back through the real endpoint."""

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
from old_consumer import OldLesson
from server.content.api import v1, v2
from server.content.schemas import LessonResponse
from server.content.seed import plain, seed, stressed
from server.content.services.lesson_item import grade
from server.core.db import get_session
from server.core.errors import install_error_handlers
from server.core.settings import Settings, get_settings
from server.core.storage import get_media_urls

DSN = safe_test_dsn()
SECRET = "s" * 40


class FakeMedia:
    def url(self, key: str, asset_id: str) -> str:
        return f"https://media.test/{asset_id}"


@pytest.fixture(scope="module")
def engine():
    subprocess.run(
        ["alembic", "upgrade", "head"],
        check=True,
        capture_output=True,
        env={**os.environ, "DATABASE_URL": DSN},
    )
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
    app.include_router(v2)

    def provide():
        with Session(bind=db, join_transaction_mode="create_savepoint") as s:
            yield s

    app.dependency_overrides[get_session] = provide
    app.dependency_overrides[get_media_urls] = FakeMedia
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, database_url=DSN, jwt_secret=SECRET
    )
    return TestClient(app, raise_server_exceptions=False)


def student(db, explain: str) -> dict:
    user = db.execute(
        text(
            "INSERT INTO user_account (email, password_hash, full_name, role, native_lang, "
            "ui_lang, explain_lang) VALUES (:e, 'x', 'S', 'student', 'ar', :x, :x) RETURNING id"
        ),
        {"e": f"{explain}@x.org", "x": explain},
    ).scalar_one()
    value = jwt.encode(
        {"sub": str(user), "exp": datetime.now(UTC) + timedelta(minutes=5)}, SECRET, "HS256"
    )
    return {"Authorization": f"Bearer {value}"}


def lesson(client, db, seeded, explain: str, version: str = "v2") -> dict:
    response = client.get(
        f"/api/{version}/content/lessons/{seeded.lesson_id}", headers=student(db, explain)
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_plain_and_stressed_forms_come_from_one_source():
    assert plain("уч[у́сь]") == "учусь"
    assert stressed("уч[у́сь]") == "учу́сь"
    assert stressed("жить") is None


def test_running_it_twice_changes_nothing(session, db):
    first = seed(session)
    session.flush()
    before = db.execute(text("SELECT count(*) FROM lexeme")).scalar_one()
    second = seed(session)
    assert (first.created, second.created) == (True, False)
    assert second.lesson_id == first.lesson_id
    assert db.execute(text("SELECT count(*) FROM lexeme")).scalar_one() == before


def test_the_author_cannot_log_in(seeded, db):
    value = db.execute(text(
        "SELECT password_hash FROM user_account WHERE email = 'content-seed@ponyatno.local'"
    )).scalar_one()
    assert value == "!"


def test_it_passes_the_contract(client, db, seeded):
    LessonResponse.model_validate(lesson(client, db, seeded, "ar"))


def test_it_follows_the_lesson_steps_in_order(client, db, seeded):
    types = [i["type"] for i in lesson(client, db, seeded, "ar")["items"]]
    assert types == (
        ["vocabulary"] * 8 + ["sentence"] * 5 + ["verb"] * 2 + ["grammar", "dialogue"]
        + ["sentence"] * 3 + ["exercise"] * 11
    )


def test_it_can_be_published_russian_and_english_are_complete(client, db, seeded):
    """Д-32: every item has Russian text and an English translation."""
    body = lesson(client, db, seeded, "en")
    assert body["lang"]["missing_explanations"] == []


def test_arabic_is_complete_too(client, db, seeded):
    assert lesson(client, db, seeded, "ar")["lang"]["missing_explanations"] == []


def test_french_falls_back_to_english_and_declares_it(client, db, seeded):
    body = lesson(client, db, seeded, "fr")
    assert body["title_explain"] == "At university"
    entries = body["lang"]["missing_explanations"]
    assert entries
    assert {e["used_lang"] for e in entries} == {"en"}


def test_marked_text_reaches_the_client(client, db, seeded):
    items = lesson(client, db, seeded, "ar")["items"]
    sentence = next(i for i in items if i["type"] == "sentence")
    assert sentence["target"]["text"] == "Я учусь в университете."
    assert sentence["target"]["marked_text"] == "Я учу́сь в университе́т[е]."


def test_words_show_their_examples(client, db, seeded):
    items = lesson(client, db, seeded, "ar")["items"]
    word = next(i for i in items if i["lexeme"]["form"] == "университет")
    assert word["lexeme"]["stressed_form"] == "университе́т"
    assert word["examples"][0]["explain"]["text"] == "أدرس في الجامعة."


def test_a_verb_shows_six_present_forms(client, db, seeded):
    items = lesson(client, db, seeded, "ar")["items"]
    verb = next(i for i in items if i["type"] == "verb")
    assert [f["form"] for f in verb["forms"]] == [
        "учусь", "учишься", "учится", "учимся", "учитесь", "учатся",
    ]


def test_the_dialogue_has_seven_lines(client, db, seeded):
    items = lesson(client, db, seeded, "ar")["items"]
    dialogue = next(i for i in items if i["type"] == "dialogue")
    assert len(dialogue["lines"]) == 7
    assert dialogue["lines"][1]["speaker"] == "Секретарь"


def test_each_exercise_grades_its_own_answer(client, db, seeded, session):
    items = lesson(client, db, seeded, "ar")["items"]
    exercises = [i for i in items if i["type"] == "exercise"]
    for exercise in exercises:
        validation = exercise["validation"]
        if "correct_option_id" in validation:
            right = {"id": validation["correct_option_id"]}
        else:
            right = validation
        assert grade(session, exercise_id=exercise["exercise_id"], answer=right)
        assert not grade(session, exercise_id=exercise["exercise_id"], answer={"id": "z"})


def test_an_old_client_reads_it_through_v1(client, db, seeded):
    OldLesson.model_validate(lesson(client, db, seeded, "ar", "v1"))
