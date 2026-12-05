"""Migration 004 - behaviour of every decision it implements (Д-61, Д-51,
Д-52, Д-53), checked with real rows, not by looking constraints up.

Safety (R1 / O-1): these tests run only against TEST_DATABASE_URL whose
database name ends in ``_test``. The check runs at import, before any
connection: the migration tests elsewhere run ``downgrade base``.

Every test works inside its own transaction and rolls it back; each
expected failure runs inside a savepoint, so one rejected row does not abort
the tests after it.
"""
from __future__ import annotations

import os
import re
import subprocess
from urllib.parse import urlparse

import pytest

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError

from _safety import safe_test_dsn


TEST_URL = safe_test_dsn()


@pytest.fixture(scope="module")
def engine():
    env = {**os.environ, "DATABASE_URL": TEST_URL}
    subprocess.run(["alembic", "upgrade", "head"], check=True, env=env, capture_output=True)
    eng = sa.create_engine(TEST_URL, future=True)
    yield eng
    eng.dispose()


@pytest.fixture
def tx(engine):
    with engine.connect() as conn:
        trans = conn.begin()
        yield conn
        trans.rollback()


def one(_conn, _sql, **p):
    return _conn.execute(sa.text(_sql), p).scalar_one()


def rejected(_conn, _sql, _constraint, **p):
    with pytest.raises(IntegrityError) as exc:
        with _conn.begin_nested():
            _conn.execute(sa.text(_sql), p)
    assert _constraint in str(exc.value), str(exc.value).splitlines()[0]


@pytest.fixture
def base(tx):
    """The smallest world every test needs: a user, a published lesson, a word,
    a published rule and a published exercise."""
    c = tx
    o = {}
    o["user"] = one(c, "INSERT INTO user_account (email, password_hash, full_name, role, "
                       "native_lang, ui_lang, explain_lang) VALUES ('s@x.org', 'x', 'S', "
                       "'student', 'ar', 'ar', 'ar') RETURNING id")
    c.execute(sa.text("INSERT INTO level (code, title, position) VALUES ('a1', '{\"ru\": \"A1\"}', 1)"))
    topic = one(c, "INSERT INTO topic (level_code, slug, title, position, status) "
                   "VALUES ('a1', 'uni', '{\"ru\": \"Университет\"}', 1, 'published') RETURNING id")
    o["lesson"] = one(c, "INSERT INTO lesson (topic_id, slug, title, position, status, published_at, "
                         "author_id) VALUES (:t, 'hall', '{\"ru\": \"В аудитории\"}', 1, 'published', "
                         "now(), :u) RETURNING id", t=topic, u=o["user"])
    concept = one(c, "INSERT INTO concept (slug) VALUES ('board') RETURNING id")
    # No status given: the default keeps plain inserts and imports working.
    o["lexeme"] = one(c, "INSERT INTO lexeme (concept_id, lang, form, pos) "
                         "VALUES (:c, 'ru', 'доска', 'noun') RETURNING id", c=concept)
    o["rule"] = one(c, "INSERT INTO grammar_rule (code, level_code, title, position, status) "
                       "VALUES ('prep_case', 'a1', '{\"ru\": \"Предложный\"}', 1, 'published') RETURNING id")
    o["exercise"] = one(c, "INSERT INTO exercise (kind, answer_mode, level_code, payload, correct, "
                           "source, status) VALUES ('mcq', 'client', 'a1', '{}', '{}', 'authored', "
                           "'published') RETURNING id")
    o["quiz"] = one(c, "INSERT INTO quiz (author_id, title, question_count, content_version) "
                       "VALUES (:u, 'Тест', 1, 'bank-2026-11-19') RETURNING id", u=o["user"])
    return o


# --- Д-61: the result knows the revision it was earned on -----------------------

PROGRESS = ("INSERT INTO lesson_progress (user_id, lesson_id, status, started_at, lesson_revision) "
            "VALUES (:u, :l, 'in_progress', now(), :r)")


def test_progress_records_the_revision_of_the_lesson(tx, base):
    tx.execute(sa.text(PROGRESS), {"u": base["user"], "l": base["lesson"], "r": 1})
    rejected(tx, "INSERT INTO lesson_progress (user_id, lesson_id, status) "
                 "VALUES (:u, :l, 'in_progress')", "lesson_revision", u=base["user"], l=base["lesson"])


def test_revision_is_positive(tx, base):
    rejected(tx, PROGRESS, "ck_lesson_progress_lesson_revision_positive",
             u=base["user"], l=base["lesson"], r=0)


def test_a_new_revision_does_not_rewrite_finished_progress(tx, base):
    tx.execute(sa.text(PROGRESS), {"u": base["user"], "l": base["lesson"], "r": 1})
    tx.execute(sa.text("UPDATE lesson SET revision = 2, status = 'draft', published_at = NULL "
                       "WHERE id = :l"), {"l": base["lesson"]})
    assert one(tx, "SELECT lesson_revision FROM lesson_progress WHERE lesson_id = :l",
               l=base["lesson"]) == 1


# --- Д-61(а): a card is suspended, not deleted ----------------------------------

CARD = "INSERT INTO review_card (user_id, card_type, lexeme_id, due_at) VALUES (:u, 'meaning', :x, now()) RETURNING id"


def test_a_new_card_is_active(tx, base):
    card = one(tx, CARD, u=base["user"], x=base["lexeme"])
    assert one(tx, "SELECT status FROM review_card WHERE id = :c", c=card) == "active"


def test_suspension_and_its_date_go_together(tx, base):
    card = one(tx, CARD, u=base["user"], x=base["lexeme"])
    rejected(tx, "UPDATE review_card SET status = 'suspended' WHERE id = :c",
             "ck_review_card_suspended_at_matches_status", c=card)
    rejected(tx, "UPDATE review_card SET suspended_at = now() WHERE id = :c",
             "ck_review_card_suspended_at_matches_status", c=card)
    rejected(tx, "UPDATE review_card SET status = 'deleted', suspended_at = now() WHERE id = :c",
             "ck_review_card_status_known", c=card)
    tx.execute(sa.text("UPDATE review_card SET status = 'suspended', suspended_at = now() "
                       "WHERE id = :c"), {"c": card})


def test_the_daily_queue_skips_suspended_cards(tx, base):
    card = one(tx, CARD, u=base["user"], x=base["lexeme"])
    tx.execute(sa.text("UPDATE review_card SET status = 'suspended', suspended_at = now() "
                       "WHERE id = :c"), {"c": card})
    assert one(tx, "SELECT count(*) FROM review_card WHERE user_id = :u AND status = 'active' "
                   "AND due_at <= now()", u=base["user"]) == 0
    # ...and the history is still there.
    assert one(tx, "SELECT count(*) FROM review_card WHERE id = :c", c=card) == 1


# --- Д-51: a quiz names the content version it came from -----------------------

def test_quiz_needs_a_content_version(tx, base):
    rejected(tx, "INSERT INTO quiz (author_id, title, question_count) VALUES (:u, 'q', 1)",
             "content_version", u=base["user"])
    rejected(tx, "INSERT INTO quiz (author_id, title, question_count, content_version) "
                 "VALUES (:u, 'q', 1, '  ')", "ck_quiz_content_version_not_blank", u=base["user"])


def test_composition_is_the_question_rows_not_a_second_list(engine):
    """Д-51 as changed 19.11: no selected_exercise_ids. The questions of a quiz
    are its quiz_question rows - from an exercise, a word or a verb form."""
    cols = {c["name"] for c in sa.inspect(engine).get_columns("quiz")}
    assert "content_version" in cols and "selected_exercise_ids" not in cols


def test_a_question_built_from_a_word_is_part_of_the_composition(tx, base):
    tx.execute(sa.text("INSERT INTO quiz_question (quiz_id, position, kind, lexeme_id, "
                       "prompt_snapshot, correct_snapshot) VALUES (:q, 1, 'mcq', :x, "
                       "'{\"ru\": \"доска\"}', '{\"id\": \"a\"}')"), {"q": base["quiz"], "x": base["lexeme"]})
    src = tx.execute(sa.text("SELECT exercise_id, lexeme_id FROM quiz_question WHERE quiz_id = :q"),
                     {"q": base["quiz"]}).one()
    assert src == (None, base["lexeme"])


# --- Д-52: published content is withdrawn, not deleted --------------------------

@pytest.mark.parametrize("table,key", [
    ("lesson", "lesson"), ("exercise", "exercise"), ("grammar_rule", "rule"), ("lexeme", "lexeme"),
])
def test_withdrawal_needs_its_date_and_keeps_the_row(tx, base, table, key):
    row = base[key]
    rejected(tx, f"UPDATE {table} SET status = 'withdrawn' WHERE id = :r",
             f"ck_{table}_withdrawn_at_matches_status", r=row)
    rejected(tx, f"UPDATE {table} SET withdrawn_at = now() WHERE id = :r",
             f"ck_{table}_withdrawn_at_matches_status", r=row)
    tx.execute(sa.text(f"UPDATE {table} SET status = 'withdrawn', withdrawn_at = now() "
                       f"WHERE id = :r"), {"r": row})
    assert one(tx, f"SELECT status FROM {table} WHERE id = :r", r=row) == "withdrawn"


def test_a_withdrawn_lesson_keeps_its_publication_date(tx, base):
    tx.execute(sa.text("UPDATE lesson SET status = 'withdrawn', withdrawn_at = now() WHERE id = :l"),
               {"l": base["lesson"]})
    assert one(tx, "SELECT published_at IS NOT NULL FROM lesson WHERE id = :l", l=base["lesson"])


def test_a_draft_is_deleted_not_withdrawn(tx, base):
    draft = one(tx, "INSERT INTO lesson (topic_id, slug, title, position, status, author_id) "
                    "SELECT topic_id, 'draft', title, 2, 'draft', author_id FROM lesson "
                    "WHERE id = :l RETURNING id", l=base["lesson"])
    rejected(tx, "UPDATE lesson SET status = 'withdrawn', withdrawn_at = now() WHERE id = :d",
             "ck_lesson_published_at_matches_status", d=draft)
    tx.execute(sa.text("DELETE FROM lesson WHERE id = :d"), {"d": draft})


def test_a_withdrawn_word_keeps_its_review_history(tx, base):
    card = one(tx, CARD, u=base["user"], x=base["lexeme"])
    tx.execute(sa.text("UPDATE lexeme SET status = 'withdrawn', withdrawn_at = now() WHERE id = :x"),
               {"x": base["lexeme"]})
    tx.execute(sa.text("UPDATE review_card SET status = 'suspended', suspended_at = now() "
                       "WHERE lexeme_id = :x"), {"x": base["lexeme"]})       # the service does this
    assert one(tx, "SELECT status FROM review_card WHERE id = :c", c=card) == "suspended"


@pytest.mark.parametrize("table", ["lexeme", "review_card"])
def test_status_rejects_unknown_values(tx, base, table):
    sql = (f"UPDATE {table} SET status = 'archived' WHERE id = :r")
    row = base["lexeme"] if table == "lexeme" else one(tx, CARD, u=base["user"], x=base["lexeme"])
    rejected(tx, sql, f"ck_{table}_status_known", r=row)


# --- Д-53: one list of exercise kinds -------------------------------------------

def _kinds(c, name):
    d = one(c, "SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = :n", n=name)
    return set(re.findall(r"'([a-z_]+)'::text", d))


def test_quiz_question_accepts_exactly_the_exercise_kinds(tx):
    assert _kinds(tx, "ck_quiz_question_kind_valid") == _kinds(tx, "ck_exercise_kind_valid")
    assert "locate" in _kinds(tx, "ck_quiz_question_kind_valid")


def test_a_typo_in_the_kind_is_rejected(tx, base):
    rejected(tx, "INSERT INTO quiz_question (quiz_id, position, kind, prompt_snapshot, "
                 "correct_snapshot) VALUES (:q, 1, 'locat', '{}', '{}')",
             "ck_quiz_question_kind_valid", q=base["quiz"])


def test_the_models_use_one_kind_list():
    from server.content.models.material import Exercise
    from server.learner.models.assessment import QuizQuestion

    def model_kinds(table):
        ck = next(c for c in table.constraints
                  if getattr(c, "name", "") and str(c.name).endswith("kind_valid"))
        return set(re.findall(r"'([a-z_]+)'", str(ck.sqltext)))

    assert model_kinds(QuizQuestion.__table__) == model_kinds(Exercise.__table__)


# --- the migration and the models describe the same schema ----------------------

def test_schema_matches_the_models(engine):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    import server.models  # noqa: F401 - registers all 31 tables
    from server.core.base import Base

    with engine.connect() as c:
        diff = compare_metadata(MigrationContext.configure(c, opts={"compare_type": True}),
                                Base.metadata)
    assert diff == [], f"schema and models differ: {diff}"
