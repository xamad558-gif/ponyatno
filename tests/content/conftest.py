"""Rows the lesson_item tests point at.

Inserted through the test's own session and flushed, never committed, so the
session fixture's rollback removes them after every test.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from sqlalchemy import text


def _one(session, sql: str, **params) -> int:
    return session.execute(text(sql), params).scalar_one()


@pytest.fixture
def seed(session):
    author = _one(
        session,
        "INSERT INTO user_account (email, password_hash, full_name, role, "
        "native_lang, ui_lang, explain_lang) "
        "VALUES ('seed@example.org', 'x', 'Seed Editor', 'editor', 'ru', 'ru', 'ru') "
        "RETURNING id",
    )
    session.execute(
        text("INSERT INTO level (code, title, position) "
             "VALUES ('a1', '{\"ru\": \"A1\"}', 1)")
    )
    topic = _one(
        session,
        "INSERT INTO topic (level_code, slug, title, position, status) "
        "VALUES ('a1', 'university', '{\"ru\": \"В университете\"}', 1, 'draft') "
        "RETURNING id",
    )
    lesson = _one(
        session,
        "INSERT INTO lesson (topic_id, slug, title, position, status, author_id) "
        "VALUES (:t, 'intro', '{\"ru\": \"Знакомство\"}', 1, 'draft', :a) "
        "RETURNING id",
        t=topic, a=author,
    )
    dialogue = _one(
        session,
        "INSERT INTO dialogue (topic_id, slug, title, level_code, status) "
        "VALUES (:t, 'dean-office', '{\"ru\": \"В деканате\"}', 'a1', 'draft') "
        "RETURNING id",
        t=topic,
    )

    def lexeme(slug: str, form: str, pos: str) -> int:
        concept = _one(
            session,
            "INSERT INTO concept (slug, topic_id, level_code) "
            "VALUES (:s, :t, 'a1') RETURNING id",
            s=slug, t=topic,
        )
        return _one(
            session,
            "INSERT INTO lexeme (concept_id, lang, form, pos) "
            "VALUES (:c, 'ru', :f, :p) RETURNING id",
            c=concept, f=form, p=pos,
        )

    noun = lexeme("window", "окно", "noun")
    verb = lexeme("to-read", "читать", "verb")
    verb_no_profile = lexeme("to-write", "писать", "verb")
    session.execute(
        text("INSERT INTO verb_profile (lexeme_id, aspect) VALUES (:l, 'нсв')"),
        {"l": verb},
    )
    session.flush()
    return SimpleNamespace(
        lesson_id=lesson,
        dialogue_id=dialogue,
        noun_lexeme_id=noun,
        verb_lexeme_id=verb,
        verb_lexeme_no_profile_id=verb_no_profile,
    )
