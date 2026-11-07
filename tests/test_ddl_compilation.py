"""PostgreSQL DDL compilation.

The middle of three layers:

    1. metadata audit  — engineering of the model (FK actions, indexes, names)
    2. DDL compilation — does PostgreSQL DDL actually render? (this file)
    3. migration test  — does PostgreSQL accept it, and can it be undone?

Layer 1 cannot catch a malformed expression: passing the type ``Text("…")``
instead of the construct ``text("…")`` to ``postgresql_where`` produces a
perfectly valid-looking Index object that only explodes at DDL time. This
file caught exactly that, and costs milliseconds.
"""

from __future__ import annotations

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateSequence, CreateTable

import server.models  # noqa: F401 — registers every table
from server.core.base import Base
from server.core.db_types import CREATE_LANG_CODE_DOMAIN

DIALECT = postgresql.dialect()
TABLES = list(Base.metadata.sorted_tables)


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.name)
def test_create_table_compiles(table):
    sql = str(CreateTable(table).compile(dialect=DIALECT))
    assert sql.startswith("\nCREATE TABLE") or sql.startswith("CREATE TABLE")


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.name)
def test_indexes_compile(table):
    for ix in table.indexes:
        str(CreateIndex(ix).compile(dialect=DIALECT))


def test_sequence_compiles():
    str(CreateSequence(server.models.sentence_group_seq).compile(dialect=DIALECT))


def test_postgres_specific_features_are_present():
    """The three things that must survive into the migration, and that
    Alembic's autogenerate will not write for us."""
    ddl = {
        t.name: str(CreateTable(t).compile(dialect=DIALECT)) for t in TABLES
    }

    # PG15 semantics: without this, every past-tense row (person IS NULL)
    # could be inserted twice.
    assert "UNIQUE NULLS NOT DISTINCT" in ddl["verb_form"]

    # Generated search key for the dictionary.
    assert "GENERATED ALWAYS AS" in ddl["lexeme"]
    assert "search_norm(form" in ddl["lexeme"]

    # The domain is referenced by name; it must exist before the tables.
    assert "lang_code" in ddl["lexeme"]
    assert "CREATE DOMAIN lang_code" in CREATE_LANG_CODE_DOMAIN


def test_partial_indexes_render_their_predicate():
    """A partial index whose WHERE clause silently disappeared would become a
    full unique index and reject legitimate rows — free practice repeating an
    exercise, for instance."""
    expected = {
        "uq_attempt_answer_attempt_id_quiz_question_id": "quiz_question_id IS NOT NULL",
        "ix_attempt_answer_grammar_code_answered_at": "NOT is_correct",
        "uq_review_card_user_id_lexeme_id_card_type": "lexeme_id IS NOT NULL",
        "uq_review_card_user_id_verb_form_id_card_type": "verb_form_id IS NOT NULL",
        "uq_review_card_user_id_grammar_rule_id_card_type": "grammar_rule_id IS NOT NULL",
    }
    rendered = {
        str(ix.name): str(CreateIndex(ix).compile(dialect=DIALECT))
        for t in TABLES
        for ix in t.indexes
    }
    for name, predicate in expected.items():
        assert name in rendered, f"{name} is missing"
        sql = rendered[name]
        assert "WHERE" in sql, f"{name} lost its predicate"
        assert predicate in sql, f"{name}: expected WHERE {predicate}, got {sql}"


def test_cascade_rules_render():
    """Spot-check the three deletion policies actually reach the DDL."""
    ddl = {t.name: str(CreateTable(t).compile(dialect=DIALECT)) for t in TABLES}
    assert "ON DELETE CASCADE" in ddl["lesson_item"]      # child of lesson
    assert "ON DELETE RESTRICT" in ddl["lesson_item"]     # content in use
    assert "ON DELETE SET NULL" in ddl["attempt_answer"]  # historical record
