"""``python -m server.demo``: the lessons and the six demonstration accounts."""

from __future__ import annotations

import pytest
from argon2 import PasswordHasher
from sqlalchemy import text

from contract.test_seed_lesson import db, engine, session  # noqa: F401  (fixtures)
from server.demo import GROUP, prepare
from server.learner.services import unit_tests
from server.learner.services.progress import course_order

PASSWORD = "demo-pass-1"
EMAILS = ("admin@demo.test", "olga@demo.test", "amal@demo.test", "moussa@demo.test",
          "layla@demo.test", "reviewer@demo.test")


def accounts(db) -> dict[str, tuple]:
    rows = db.execute(text(
        "SELECT email, role, native_lang, explain_lang, ui_lang, is_active, password_hash, id "
        "FROM user_account WHERE email LIKE '%@demo.test'"
    )).all()
    return {r[0]: tuple(r[1:]) for r in rows}


def counts(db) -> tuple:
    return db.execute(text(
        "SELECT (SELECT count(*) FROM user_account), (SELECT count(*) FROM study_group), "
        "(SELECT count(*) FROM group_member), (SELECT count(*) FROM lesson_progress), "
        "(SELECT count(*) FROM lesson), (SELECT count(*) FROM media_asset)"
    )).one()


def test_six_accounts_with_their_roles_languages_and_password(session, db):
    result = prepare(session, PASSWORD)
    found = accounts(db)
    assert set(found) == set(EMAILS) and result["accounts"] == 6
    roles = {email: row[0] for email, row in found.items()}
    assert roles == {"admin@demo.test": "admin", "olga@demo.test": "teacher", "amal@demo.test": "student",
                     "moussa@demo.test": "student", "layla@demo.test": "student", "reviewer@demo.test": "editor"}
    assert found["moussa@demo.test"][1:4] == ("bm", "fr", "fr")
    assert found["amal@demo.test"][1:4] == ("ar", "ar", "ar")
    assert found["olga@demo.test"][2:4] == ("ru", "ru")
    for _, _, _, _, active, hashed, _ in found.values():
        assert active and PasswordHasher().verify(hashed, PASSWORD)


def test_the_lessons_are_loaded(session, db):
    result = prepare(session, PASSWORD)
    assert db.execute(text("SELECT count(*) FROM lesson WHERE status = 'published'")).scalar_one() >= 34
    assert result["lessons"] >= 34


def test_the_group_holds_amal_and_moussa(session, db):
    prepare(session, PASSWORD)
    members = db.execute(text(
        "SELECT u.email FROM group_member m JOIN study_group g ON g.id = m.study_group_id "
        "JOIN user_account u ON u.id = m.user_id "
        "JOIN user_account t ON t.id = g.teacher_id "
        "WHERE g.name = :g AND t.email = 'olga@demo.test' AND m.status = 'active' AND g.is_active"
    ), {"g": GROUP}).scalars().all()
    assert sorted(members) == ["amal@demo.test", "moussa@demo.test"]


def test_layla_finished_unit_1_and_its_test_is_open(session, db):
    result = prepare(session, PASSWORD)
    from server.core.models import UserAccount
    layla = session.query(UserAccount).filter_by(email="layla@demo.test").one()
    amal = session.query(UserAccount).filter_by(email="amal@demo.test").one()
    first = course_order(session)[0].topic.id
    assert result["unit_1_lessons_done"] == 7
    assert unit_tests.status(session, layla, first)["available"]
    assert not unit_tests.status(session, amal, first)["available"]
    assert unit_tests.status(session, layla, first)["attempts"] == 0     # the test itself is for the demonstration


def test_running_it_again_adds_nothing_and_resets_the_password(session, db):
    prepare(session, PASSWORD)
    before, ids = counts(db), {e: r[-1] for e, r in accounts(db).items()}
    db.execute(text("UPDATE group_member SET status = 'removed' WHERE user_id = :i"), {"i": ids["amal@demo.test"]})
    db.execute(text("UPDATE user_account SET is_active = false WHERE email = 'olga@demo.test'"))
    prepare(session, "another-pass-2")
    assert counts(db) == before
    again = accounts(db)
    assert {e: r[-1] for e, r in again.items()} == ids
    assert all(r[4] and PasswordHasher().verify(r[5], "another-pass-2") for r in again.values())
    assert db.execute(text("SELECT status FROM group_member WHERE user_id = :i"),
                      {"i": ids["amal@demo.test"]}).scalar_one() == "active"


def test_it_never_takes_over_an_account_of_another_role(session, db):
    db.execute(text(
        "INSERT INTO user_account (email, password_hash, full_name, role, native_lang, ui_lang, explain_lang) "
        "VALUES ('olga@demo.test', 'x', 'Olga', 'student', 'ru', 'ar', 'ar')"
    ))
    with pytest.raises(ValueError):
        prepare(session, PASSWORD)


def test_a_short_password_is_refused(session):
    with pytest.raises(ValueError):
        prepare(session, "short")
