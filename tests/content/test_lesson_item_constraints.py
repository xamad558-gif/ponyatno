"""lesson_item integrity — the eight cases.

Split by who enforces what:

  * the DATABASE rejects wrong/multiple/zero references (single-row rules,
    expressible as CHECK);
  * the SERVICE rejects item_type='verb' pointing at a lexeme with no
    verb_profile (a rule that needs to read another table).

That split is the design principle for the whole project:

    Ограничения целостности внутри одной записи контролируются СУБД,
    а бизнес-правила, требующие обращения к связанным сущностям,
    проверяются на уровне сервисного слоя.

Run against a real PostgreSQL 15+ (the CHECKs are server-side; SQLite would
silently pass everything).
"""

from __future__ import annotations


import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import server.models  # noqa: F401 — registers every table in Base.metadata
from server.core.base import Base
from server.core.db_types import CREATE_LANG_CODE_DOMAIN

from _safety import safe_test_dsn

TEST_DSN = safe_test_dsn()


SCHEMA = "content_test"


@pytest.fixture(scope="module")
def engine(support_sql):
    """A throw-away schema, not the public one.

    CI runs the migration test and this file against the SAME database. If
    this fixture dropped and re-created tables in ``public``, it would destroy
    what ``alembic upgrade head`` built (and leave ``alembic_version`` claiming
    the schema exists). Everything here - tables, the lang_code domain, the
    SQL functions, the sequence - lives in its own schema and goes away with
    one DROP SCHEMA. pg_trgm is installed once, into ``public``, where
    ``search_path`` still finds it.
    """
    eng = create_engine(
        TEST_DSN,
        future=True,
        connect_args={"options": f"-c search_path={SCHEMA},public"},
    )
    with eng.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm SCHEMA public"))
        conn.execute(text(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE"))
        conn.execute(text(f"CREATE SCHEMA {SCHEMA}"))
        conn.execute(text(CREATE_LANG_CODE_DOMAIN))
        for sql in support_sql["create"]:
            conn.execute(text(sql))
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()
    cleanup = create_engine(TEST_DSN, future=True)
    with cleanup.begin() as conn:
        conn.execute(text(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE"))
    cleanup.dispose()


@pytest.fixture
def session(engine):
    with Session(engine) as s:
        yield s
        s.rollback()


def insert_item(session: Session, **kwargs):
    """Raw INSERT so the database, not the ORM, is what rejects the row."""
    cols = ", ".join(kwargs)
    vals = ", ".join(f":{k}" for k in kwargs)
    session.execute(
        text(f"INSERT INTO lesson_item ({cols}) VALUES ({vals})"), kwargs
    )
    session.flush()


# --- accepted ----------------------------------------------------------------

def test_vocabulary_with_noun_lexeme(session, seed):
    insert_item(
        session,
        lesson_id=seed.lesson_id,
        item_type="vocabulary",
        position=1,
        lexeme_id=seed.noun_lexeme_id,
    )


def test_vocabulary_with_verb_lexeme(session, seed):
    """A verb shown as plain vocabulary is legitimate: читать may appear for
    its meaning long before the lesson that teaches its conjugation."""
    insert_item(
        session,
        lesson_id=seed.lesson_id,
        item_type="vocabulary",
        position=2,
        lexeme_id=seed.verb_lexeme_id,
    )


def test_verb_with_verb_lexeme_and_profile(session, seed):
    insert_item(
        session,
        lesson_id=seed.lesson_id,
        item_type="verb",
        position=3,
        lexeme_id=seed.verb_lexeme_id,
        options='{"tenses": ["present"], "persons": [1, 2]}',
    )


# --- rejected by the database ------------------------------------------------

def test_grammar_type_with_dialogue_ref_is_rejected(session, seed):
    with pytest.raises(IntegrityError, match="type_matches_ref"):
        insert_item(
            session,
            lesson_id=seed.lesson_id,
            item_type="grammar",
            position=4,
            dialogue_id=seed.dialogue_id,
        )


def test_two_references_are_rejected(session, seed):
    with pytest.raises(IntegrityError, match="exactly_one_ref"):
        insert_item(
            session,
            lesson_id=seed.lesson_id,
            item_type="vocabulary",
            position=5,
            lexeme_id=seed.noun_lexeme_id,
            dialogue_id=seed.dialogue_id,
        )


def test_zero_references_are_rejected(session, seed):
    with pytest.raises(IntegrityError, match="exactly_one_ref"):
        insert_item(
            session, lesson_id=seed.lesson_id, item_type="vocabulary", position=6
        )


def test_duplicate_position_in_same_lesson_is_rejected(session, seed):
    insert_item(
        session,
        lesson_id=seed.lesson_id,
        item_type="vocabulary",
        position=7,
        lexeme_id=seed.noun_lexeme_id,
    )
    with pytest.raises(IntegrityError, match="uq_lesson_item_lesson_id_position"):
        insert_item(
            session,
            lesson_id=seed.lesson_id,
            item_type="vocabulary",
            position=7,
            lexeme_id=seed.verb_lexeme_id,
        )


# --- rejected by the service layer -------------------------------------------

def test_verb_type_with_noun_lexeme_is_rejected_by_service(session, seed):
    """The database cannot see lexeme.pos from lesson_item, so this rule lives
    in LessonItemService — and must be tested there, not here."""
    from server.content.services.lesson_item import LessonItemService, InvalidItem

    service = LessonItemService(session)
    with pytest.raises(InvalidItem, match="pos"):
        service.add(
            lesson_id=seed.lesson_id,
            item_type="verb",
            position=8,
            lexeme_id=seed.noun_lexeme_id,
        )


def test_verb_without_verb_profile_is_rejected_by_service(session, seed):
    from server.content.services.lesson_item import LessonItemService, InvalidItem

    service = LessonItemService(session)
    with pytest.raises(InvalidItem, match="verb_profile"):
        service.add(
            lesson_id=seed.lesson_id,
            item_type="verb",
            position=9,
            lexeme_id=seed.verb_lexeme_no_profile_id,
        )
