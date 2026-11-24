"""The language reviewer: an editor account that reads every lesson."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt
import pytest
from argon2 import PasswordHasher
from sqlalchemy import text

from contract.test_seed_lesson import SECRET, client, db, engine, seeded, session  # noqa: F401  (fixtures)
from server.content.reviewer import reviewer

PASSWORD = "review-pass-1"


def bearer(user_id: int) -> dict:
    value = jwt.encode({"sub": str(user_id), "exp": datetime.now(UTC) + timedelta(minutes=5)}, SECRET, "HS256")
    return {"Authorization": f"Bearer {value}"}


def test_the_reviewer_is_an_editor_who_may_review(session):
    row = reviewer(session, email="Reviewer@Example.org", full_name="Рецензент", password=PASSWORD)
    assert row.role == "editor" and row.can_review_content and row.is_active
    assert (row.explain_lang, row.ui_lang) == ("ar", "ru")
    assert PasswordHasher().verify(row.password_hash, PASSWORD)


def test_running_it_again_updates_the_same_account(session):
    first = reviewer(session, email="reviewer@example.org", full_name="A", password=PASSWORD)
    again = reviewer(session, email="REVIEWER@example.org", full_name="B", password="another-pass", explain_lang="fr")
    assert again.id == first.id
    assert (again.full_name, again.explain_lang) == ("B", "fr")
    assert PasswordHasher().verify(again.password_hash, "another-pass")


def test_it_never_turns_a_student_into_an_editor(session, db):
    db.execute(text(
        "INSERT INTO user_account (email, password_hash, full_name, role, native_lang, ui_lang, explain_lang) "
        "VALUES ('amal@x.org', 'x', 'Amal', 'student', 'ar', 'ar', 'ar')"
    ))
    with pytest.raises(ValueError):
        reviewer(session, email="amal@x.org", full_name="Amal", password=PASSWORD)


def test_a_short_password_or_an_unknown_language_is_refused(session):
    with pytest.raises(ValueError):
        reviewer(session, email="r@x.org", full_name="R", password="short")
    with pytest.raises(ValueError):
        reviewer(session, email="r@x.org", full_name="R", password=PASSWORD, explain_lang="de")


def test_the_reviewer_reads_every_unit_and_lesson(client, db, seeded, session):
    row = reviewer(session, email="reviewer@example.org", full_name="R", password=PASSWORD)
    session.flush()
    headers = bearer(row.id)
    levels = client.get("/api/v1/content/levels", headers=headers)
    assert levels.status_code == 200
    topics = levels.json()["levels"][0]["topics"]
    assert len(topics) == 6
    last = seeded.lessons["pre_a1_povtorenie"]
    lesson = client.get(f"/api/v2/content/lessons/{last}", headers=headers)
    assert lesson.status_code == 200, lesson.text
    assert lesson.json()["items"]
