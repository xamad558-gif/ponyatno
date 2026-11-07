"""Layer 3: what PostgreSQL actually built.

Run against a real PostgreSQL 15+ after ``alembic upgrade head``. This is the
only layer that can see a DOMAIN, a sequence, an extension, a partial index
predicate or NULLS NOT DISTINCT — none of which exist in the metadata as
anything the first two layers can verify.

    pytest tests/test_migration_roundtrip.py

The round-trip test is the important one. ``upgrade`` working proves the
schema can be built once; ``upgrade → downgrade → upgrade`` proves it can be
built, unbuilt and rebuilt — which is what a second developer's machine, a
rebased branch and a failed deploy all actually require. First migration is
the cheapest moment to discover that a constraint or a domain cannot be
reversed.
"""

from __future__ import annotations

import os
import subprocess

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from _safety import safe_test_dsn

DSN = safe_test_dsn()

EXPECTED_TABLES = {
    "user_account",
    # content
    "level", "topic", "lesson", "lesson_item",
    "concept", "lexeme", "sentence", "lexeme_sentence",
    "verb_profile", "verb_form",
    "grammar_rule", "dialogue", "dialogue_line", "exercise",
    "content_review",
    "media_asset", "image_spot",          # 003
    # learner
    "study_group", "group_invite", "group_member",
    "learning_list", "list_item", "assignment", "assignment_user",
    "attempt", "attempt_answer", "lesson_progress", "review_card",
    "quiz", "quiz_question",
}


def alembic(*args: str) -> None:
    env = {**os.environ, "DATABASE_URL": DSN}
    subprocess.run(["alembic", *args], check=True, env=env)


@pytest.fixture(scope="module")
def migrated():
    """upgrade → downgrade → upgrade.

    If downgrade leaves anything behind, the second upgrade fails on a
    duplicate object — which is the point.
    """
    alembic("upgrade", "head")
    alembic("downgrade", "base")
    alembic("upgrade", "head")
    engine = create_engine(DSN, future=True)
    yield engine
    engine.dispose()


def test_all_31_tables_exist(migrated):
    present = set(inspect(migrated).get_table_names()) - {"alembic_version"}
    assert present == EXPECTED_TABLES, (
        f"missing: {sorted(EXPECTED_TABLES - present)} | "
        f"unexpected: {sorted(present - EXPECTED_TABLES)}"
    )
    assert len(EXPECTED_TABLES) == 31


def test_downgrade_removes_everything(migrated):
    """After downgrade to base, no table, domain, sequence or extension
    object of ours may survive. Checked by running the cycle again inside
    this test rather than trusting the fixture."""
    alembic("downgrade", "base")
    with create_engine(DSN, future=True).connect() as conn:
        tables = set(inspect(conn).get_table_names()) - {"alembic_version"}
        assert not tables, f"downgrade left tables behind: {sorted(tables)}"
        assert conn.execute(
            text("SELECT count(*) FROM pg_type WHERE typname = 'lang_code'")
        ).scalar() == 0
        assert conn.execute(
            text("SELECT count(*) FROM pg_class "
                 "WHERE relname = 'sentence_group_seq' AND relkind = 'S'")
        ).scalar() == 0
        assert conn.execute(
            text("SELECT count(*) FROM pg_extension WHERE extname = 'pg_trgm'")
        ).scalar() == 0
        assert conn.execute(
            text("SELECT count(*) FROM pg_proc "
                 "WHERE proname IN ('search_norm', 'is_lang_map')")
        ).scalar() == 0, "downgrade left a SQL function behind"
    alembic("upgrade", "head")


def test_lang_code_domain_exists_and_constrains(migrated):
    with migrated.connect() as conn:
        assert conn.execute(
            text("SELECT count(*) FROM pg_type WHERE typname = 'lang_code'")
        ).scalar() == 1
        # And it actually rejects an unsupported language.
        with pytest.raises(Exception):
            conn.execute(text("SELECT 'zh'::lang_code"))


def test_sequence_exists(migrated):
    with migrated.connect() as conn:
        assert conn.execute(
            text("SELECT count(*) FROM pg_class "
                 "WHERE relname = 'sentence_group_seq' AND relkind = 'S'")
        ).scalar() == 1


def test_pg_trgm_installed(migrated):
    with migrated.connect() as conn:
        assert conn.execute(
            text("SELECT count(*) FROM pg_extension WHERE extname = 'pg_trgm'")
        ).scalar() == 1


def test_search_form_is_generated(migrated):
    with migrated.connect() as conn:
        generated = conn.execute(
            text("SELECT is_generated FROM information_schema.columns "
                 "WHERE table_name = 'lexeme' AND column_name = 'search_form'")
        ).scalar()
        assert generated == "ALWAYS"


def test_verb_form_unique_is_nulls_not_distinct(migrated):
    """The single most important constraint: with default NULL semantics every
    past-tense form could be inserted twice."""
    with migrated.connect() as conn:
        definition = conn.execute(
            text("SELECT pg_get_constraintdef(oid) FROM pg_constraint "
                 "WHERE conname = 'uq_verb_form_verb_lexeme_id_tense_person_"
                 "number_gender'")
        ).scalar()
        assert definition is not None, "unique constraint missing"
        assert "NULLS NOT DISTINCT" in definition


@pytest.mark.parametrize(
    "index_name,predicate",
    [
        ("uq_attempt_answer_attempt_id_quiz_question_id", "quiz_question_id IS NOT NULL"),
        ("ix_attempt_answer_grammar_code_answered_at", "NOT is_correct"),
        ("uq_review_card_user_id_lexeme_id_card_type", "lexeme_id IS NOT NULL"),
        ("uq_review_card_user_id_verb_form_id_card_type", "verb_form_id IS NOT NULL"),
        ("uq_review_card_user_id_grammar_rule_id_card_type", "grammar_rule_id IS NOT NULL"),
    ],
)
def test_partial_indexes_kept_their_predicate(migrated, index_name, predicate):
    with migrated.connect() as conn:
        definition = conn.execute(
            text("SELECT indexdef FROM pg_indexes WHERE indexname = :n"),
            {"n": index_name},
        ).scalar()
        assert definition is not None, f"{index_name} was not created"
        assert "WHERE" in definition, f"{index_name} lost its predicate"
        # The predicate itself, not merely the presence of a WHERE clause:
        # `WHERE is_correct` and `WHERE NOT is_correct` are opposites and
        # both contain "WHERE".
        assert predicate.lower() in definition.lower(), (
            f"{index_name}: expected predicate {predicate!r}, got {definition}"
        )


def test_trigram_index_is_gin(migrated):
    with migrated.connect() as conn:
        definition = conn.execute(
            text("SELECT indexdef FROM pg_indexes "
                 "WHERE indexname = 'ix_lexeme_search_form_trgm'")
        ).scalar()
        assert definition is not None
        assert "gin" in definition.lower()
        assert "gin_trgm_ops" in definition


def test_every_foreign_key_has_an_explicit_action(migrated):
    """Layer 1 checks the model; this checks the database. ``a`` is NO ACTION,
    the default nobody chose."""
    with migrated.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT conrelid::regclass::text AS tbl, conname, confdeltype
                FROM pg_constraint
                WHERE contype = 'f'
                  AND connamespace = 'public'::regnamespace
            """)
        ).all()
    assert rows, "no foreign keys found — did the migration run?"
    defaulted = [(t, n) for t, n, d in rows if d == "a"]
    assert not defaulted, f"foreign keys with no ON DELETE action: {defaulted}"


def test_check_constraint_count_is_plausible(migrated):
    """Catches a migration that created tables but silently dropped their
    CHECKs — the failure mode of a hand-edited initial revision."""
    with migrated.connect() as conn:
        count = conn.execute(
            text("SELECT count(*) FROM pg_constraint "
                 "WHERE contype = 'c' "
                 "AND connamespace = 'public'::regnamespace")
        ).scalar()
    assert count >= 95, f"only {count} CHECK constraints - expected ~99"


# =============================================================================
# Migration 002 - behaviour, not just presence. Every test below runs inside a
# transaction that is rolled back, so the migrated database stays empty.
# =============================================================================

ACUTE = "́"                       # Russian stress mark
FATHA, SUKUN = "َ", "ْ"      # Arabic short vowel, no-vowel mark


@pytest.fixture
def tx(migrated):
    with migrated.connect() as conn:
        trans = conn.begin()
        yield conn
        trans.rollback()


def rejected(conn, sql: str, constraint: str | tuple[str, ...], **params) -> None:
    """The INSERT must fail on the named constraint (or on any one of several
    when a value breaks more than one: PostgreSQL reports the first in name
    order). A savepoint keeps the surrounding transaction usable."""
    expected = (constraint,) if isinstance(constraint, str) else constraint
    with pytest.raises(IntegrityError) as exc:
        with conn.begin_nested():
            conn.execute(text(sql), params)
    assert any(name in str(exc.value) for name in expected), (
        f"expected {expected}, got: {str(exc.value).splitlines()[0]}"
    )


_counter = iter(range(1, 10_000))


def make_concept(conn, slug: str | None = None) -> int:
    return conn.execute(
        text("INSERT INTO concept (slug) VALUES (:s) RETURNING id"),
        {"s": slug or f"c{next(_counter)}"},
    ).scalar_one()


def make_lexeme(conn, form: str, lang: str = "ru", pos: str = "noun",
                concept_id: int | None = None, **extra) -> int:
    concept_id = concept_id or make_concept(conn)
    cols = ["concept_id", "lang", "form", "pos", *extra]
    placeholders = ", ".join(f":{c}" for c in cols)
    return conn.execute(
        text(f"INSERT INTO lexeme ({', '.join(cols)}) "
             f"VALUES ({placeholders}) RETURNING id"),
        {"concept_id": concept_id, "lang": lang, "form": form, "pos": pos, **extra},
    ).scalar_one()


def norm(conn, value: str) -> str:
    return conn.execute(text("SELECT search_norm(:v)"), {"v": value}).scalar_one()


# --- search_norm -------------------------------------------------------------

@pytest.mark.parametrize(
    "typed,stored",
    [
        ("елка", "Ёлка"),
        ("учиться", f"учи{ACUTE}ться"),
        ("eleve", "élève"),
        ("cafe", "Café"),
        ("soeur", "sœur"),
        ("SOEUR", "sœur"),
        ("coeur", "CŒUR"),
        ("facade", "façade"),
        ("naif", "naïf"),
        ("مكتبة", f"م{FATHA}ك{SUKUN}ت{FATHA}ب{FATHA}ة"),
        ("احمد", "أحمد"),
        ("اسم", "إسم"),
        ("مستشفي", "مستشفى"),
    ],
)
def test_search_norm_matches_what_a_student_types(tx, typed, stored):
    assert norm(tx, typed) == norm(tx, stored)


@pytest.mark.parametrize(
    "a,b",
    [("мой", "мои"), ("стол", "стул"), ("كتب", "كاتب")],
)
def test_search_norm_does_not_merge_different_words(tx, a, b):
    assert norm(tx, a) != norm(tx, b)


def test_search_form_equals_search_norm_for_every_row(tx):
    """Guards the trap: CREATE OR REPLACE FUNCTION does not refresh stored
    values of a generated column. If search_norm is ever changed without
    rebuilding the column, this test fails."""
    make_lexeme(tx, "Ёлка", "ru")
    make_lexeme(tx, "Café", "fr")
    make_lexeme(tx, f"م{FATHA}ك{SUKUN}ت{FATHA}ب{FATHA}ة", "ar")
    stale = tx.execute(text(
        "SELECT count(*) FROM lexeme WHERE search_form IS DISTINCT FROM search_norm(form)"
    )).scalar()
    assert stale == 0


def test_dictionary_lookup_by_normalised_query(tx):
    make_lexeme(tx, "Ёлка", "ru")
    make_lexeme(tx, "Café", "fr")
    for query, expected in [("елка", 1), ("CAFE", 1), ("tea", 0)]:
        found = tx.execute(
            text("SELECT count(*) FROM lexeme WHERE search_form = search_norm(:q)"),
            {"q": query},
        ).scalar()
        assert found == expected, query


def test_database_locale_can_handle_cyrillic_and_arabic(tx):
    """With a C locale, lower() leaves Ё alone and pg_trgm returns an empty
    set for Cyrillic and Arabic: dictionary search then dies without an error.
    The postgres:16 image is fine; a differently initialised server may not be."""
    assert tx.execute(text("SELECT lower('Ё')")).scalar() == "ё"
    assert tx.execute(text("SELECT lower('É')")).scalar() == "é"
    for word in ("библиотека", "مكتبة"):
        trigrams = tx.execute(
            text("SELECT cardinality(show_trgm(:w))"), {"w": word}
        ).scalar()
        assert trigrams > 0, (
            "pg_trgm produced no trigrams: the database LC_CTYPE is not a "
            "UTF-8 locale. Re-create the database with e.g. --locale=C.UTF-8"
        )


# --- lexeme.position ---------------------------------------------------------

def test_lexeme_position_defaults_to_one_and_must_be_positive(tx):
    lex = make_lexeme(tx, "дядя")
    assert tx.execute(
        text("SELECT position FROM lexeme WHERE id = :i"), {"i": lex}
    ).scalar() == 1
    rejected(
        tx,
        "INSERT INTO lexeme (concept_id, lang, form, pos, position) "
        "SELECT concept_id, 'ar', 'x', 'noun', 0 FROM lexeme WHERE id = :i",
        "ck_lexeme_position_positive",
        i=lex,
    )


def test_meanings_come_back_in_position_order(tx):
    concept = make_concept(tx, "uncle")
    make_lexeme(tx, "عم", "ar", concept_id=concept, position=2)
    make_lexeme(tx, "خال", "ar", concept_id=concept, position=1)
    forms = tx.execute(
        text("SELECT form FROM lexeme WHERE concept_id = :c AND lang = 'ar' "
             "ORDER BY position, id"),
        {"c": concept},
    ).scalars().all()
    assert forms == ["خال", "عم"]


# --- stress consistency ------------------------------------------------------

def test_stressed_form_must_be_the_form_plus_the_accent(tx):
    make_lexeme(tx, "учиться", stressed_form=f"учи{ACUTE}ться")
    make_lexeme(tx, "окно")                                   # none: allowed
    concept = make_concept(tx)
    sql = ("INSERT INTO lexeme (concept_id, lang, form, pos, stressed_form) "
           "VALUES (:c, 'ru', :f, 'noun', :s)")
    rejected(tx, sql, "ck_lexeme_form_without_stress",
             c=concept, f=f"учи{ACUTE}ться", s=None)
    rejected(tx, sql, "ck_lexeme_stressed_form_matches",
             c=concept, f="учиться", s=f"учи{ACUTE}тся")


# --- sentence.marked_text ----------------------------------------------------

SENTENCE = ("INSERT INTO sentence (group_id, lang, text, marked_text, status) "
            "VALUES (nextval('sentence_group_seq'), 'ru', :t, :m, 'draft')")


def test_marked_text_must_reduce_to_the_text(tx):
    plain = "Я учусь в университете."
    good = f"Я уч[у{ACUTE}сь] в университе{ACUTE}т[е]."
    lost_a_letter = f"Я уч[у{ACUTE}сь] в университ[е]."
    tx.execute(text(SENTENCE), {"t": plain, "m": good})
    tx.execute(text(SENTENCE), {"t": plain, "m": None})       # markup optional
    rejected(tx, SENTENCE, "ck_sentence_marked_text_matches",
             t=plain, m=lost_a_letter)


# --- per-language jsonb ------------------------------------------------------

LEVEL = ("INSERT INTO level (code, title, position) "
         "VALUES (:c, CAST(:t AS jsonb), :p)")


BAD_SHAPE = ("ck_level_title_lang_map", "ck_level_title_has_ru")


def test_language_map_accepts_valid_and_rejects_bad_keys(tx):
    tx.execute(text(LEVEL), {"c": "a1", "t": '{"ru": "A1", "ar": "المستوى A1"}', "p": 1})
    cases = [
        ('{"ru": "A1", "AR": "x"}', "ck_level_title_lang_map"),    # wrong case
        ('{"ru": "A1", "zh": "x"}', "ck_level_title_lang_map"),    # unsupported
        ('{"ru": "A1", "arabic": "x"}', "ck_level_title_lang_map"),
        ('"A1"', BAD_SHAPE),                                       # not an object
        ('["A1"]', BAD_SHAPE),
        ('{"ar": "x"}', "ck_level_title_has_ru"),                  # no Russian
    ]
    for i, (value, constraint) in enumerate(cases, start=2):
        rejected(tx, LEVEL, constraint, c=f"l{i}", t=value, p=i)


# --- user_account language settings -----------------------------------------

ACCOUNT = (
    "INSERT INTO user_account (email, password_hash, full_name, role, "
    "native_lang, ui_lang, explain_lang{cols}) "
    "VALUES (:e, 'x', 'N', :role, :native, 'ar', :explain{vals}) RETURNING id"
)
PLAIN_ACCOUNT = ACCOUNT.format(cols="", vals="")


def account(conn, n, *, role="student", native="ar", explain="ar") -> int:
    return conn.execute(
        text(PLAIN_ACCOUNT),
        {"e": f"u{n}@x.org", "role": role, "native": native, "explain": explain},
    ).scalar_one()


def test_fallback_lang_defaults_to_english(tx):
    uid = account(tx, 1)
    assert tx.execute(
        text("SELECT fallback_lang FROM user_account WHERE id = :i"), {"i": uid}
    ).scalar() == "en"


def test_native_lang_is_any_language_not_only_supported_ones(tx):
    for n, code in enumerate(["zh", "tk", "fil"], start=1):
        account(tx, n, native=code)
    for n, bad in enumerate(["Chinese", "ZH", "z", "zh1", ""], start=10):
        rejected(tx, PLAIN_ACCOUNT, "ck_user_account_native_lang_format",
                 e=f"b{n}@x.org", role="student", native=bad, explain="ar")


def test_a_student_cannot_be_explained_in_the_language_being_studied(tx):
    rejected(tx, PLAIN_ACCOUNT, "ck_user_account_student_explain_not_target",
             e="s@x.org", role="student", native="ar", explain="ru")
    # A teacher's interface is Russian, so explain_lang = 'ru' is legitimate.
    account(tx, 2, role="teacher", native="ru", explain="ru")


def test_fallback_cannot_be_the_language_being_studied(tx):
    sql = ACCOUNT.format(cols=", fallback_lang", vals=", 'ru'")
    rejected(tx, sql, "ck_user_account_fallback_not_target",
             e="f@x.org", role="student", native="ar", explain="ar")


def test_explain_language_is_still_limited_to_supported_ones(tx):
    rejected(tx, PLAIN_ACCOUNT, "ck_lang_code_supported",
             e="z@x.org", role="student", native="ar", explain="zh")


# --- indexes -----------------------------------------------------------------

def test_no_redundant_index_in_the_database(migrated):
    """Asks PostgreSQL itself, and counts the indexes behind UNIQUE
    constraints and primary keys - the case that let seven duplicates into
    001_initial."""
    with migrated.connect() as conn:
        rows = conn.execute(text("""
            WITH ix AS (
              SELECT i.indrelid::regclass::text AS tbl, c.relname AS name,
                     string_to_array(i.indkey::text, ' ')::int[] AS cols,
                     i.indisunique AS uniq
              FROM pg_index i
              JOIN pg_class c ON c.oid = i.indexrelid
              JOIN pg_namespace n ON n.oid = c.relnamespace
              WHERE n.nspname = 'public'
                AND i.indpred IS NULL AND i.indexprs IS NULL
            )
            SELECT a.tbl, a.name, b.name
            FROM ix a JOIN ix b ON a.tbl = b.tbl AND a.name <> b.name
            WHERE NOT a.uniq
              AND cardinality(a.cols) <= cardinality(b.cols)
              AND b.cols[1:cardinality(a.cols)] = a.cols
        """)).all()
    assert not rows, f"redundant indexes: {rows}"
