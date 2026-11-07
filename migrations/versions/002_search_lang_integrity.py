"""002_search_lang_integrity - search for three languages, ordered meanings,
sentence markup, language settings and row-level integrity.

Revision ID: 002_search_lang_integrity
Revises: 001_initial
Create Date: -

One migration, issued BEFORE the vocabulary is imported. After the import,
changing the expression of ``lexeme.search_form`` rewrites every row, and the
new CHECKs may reject data that is already there.

What it does, in the order it does it:

  1  search_norm()         one normalisation function for ru / fr / ar, used
                           by the generated column AND by the application.
  2  is_lang_map()         validates the keys of per-language jsonb columns.
  3  lexeme.search_form    rebuilt on search_norm(). PostgreSQL 16 cannot
                           change the expression of a stored generated column
                           in place (that arrives in 17), so the column and
                           its trigram index are dropped and recreated.
  4  lexeme.position       order of the meanings of one concept in one
                           language (дядя = خال / عم). The API contract has
                           promised this column since v1.
  5  sentence.marked_text  inflection markup: ``уч[у́сь]``.
  6  user_account          fallback_lang (default 'en'), native_lang freed
                           from the content-language domain, explain_lang may
                           not equal target_lang for students.
  7  stress consistency    stressed_form must equal form plus the accent.
  8  language-map CHECKs   ten jsonb columns cannot carry a key like "AR".
  9  redundant indexes     seven indexes that are a prefix of a UNIQUE
                           constraint are dropped.

Not here, on purpose: seed data, the import of the prototype vocabulary, and
the rule "a review card / list item must point at a Russian lexeme" - that one
needs to read another table, so it lives in the service layer (Д-39).

Downgrade is the exact reverse and uses no CASCADE.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "002_search_lang_integrity"
down_revision = "001_initial"
branch_labels = None
depends_on = None

LANG_CODE = postgresql.DOMAIN("lang_code", sa.Text(), create_type=False)

# --- 1. search_norm ----------------------------------------------------------
# Source characters, in groups. Everything after the mapped part has no
# counterpart in the target string, so translate() DELETES it.
#
#   mapped:   ё Ё | à â ä ç é è ê ë î ï ô ö ù û ü ÿ | أ إ آ ٱ → ا   ة → ه
#             ى → ي   ؤ → و   ئ → ي
#   deleted:  Arabic harakat U+064B..U+0652, tatweel U+0640, superscript
#             alef U+0670, Russian combining stress mark U+0301
#
# Ligatures (œ, æ) are expanded first; lower() runs before everything so that
# the upper-case forms need no entries of their own (except Ё, listed anyway:
# lower() is locale-dependent and the C locale does not fold it).
SRC = (
    "ёЁ"                                  # ё Ё
    "àâäçéèêë"
    "îïôöùûüÿ"   # French
    "أإآٱةىؤئ"   # Arabic letters
    "ًٌٍَُِّْ"   # harakat (deleted)
    "ـٰ́"                                 # tatweel, alef, stress
)
DST = (
    "ее"                                  # е е
    "aaaceeeeiioouuuy"                              # French, 16 letters
    "ااااهيوي"
)

CREATE_SEARCH_NORM = f"""
CREATE FUNCTION search_norm(t text) RETURNS text
LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE AS $$
  SELECT translate(
    replace(replace(lower(t), E'\\u0153', 'oe'), E'\\u00e6', 'ae'),
    '{SRC}',
    '{DST}'
  )
$$
"""

# --- 2. is_lang_map ----------------------------------------------------------
# STRICT: NULL in, NULL out - a CHECK treats NULL as "passed", so nullable
# columns need no special case. CASE guards the jsonb subtraction, which
# raises on a scalar instead of returning false.
CREATE_IS_LANG_MAP = """
CREATE FUNCTION is_lang_map(j jsonb) RETURNS boolean
LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE AS $$
  SELECT CASE
    WHEN jsonb_typeof(j) = 'object'
      THEN (j - ARRAY['ru', 'ar', 'en', 'fr']) = '{}'::jsonb
    ELSE false
  END
$$
"""

OLD_SEARCH_FORM = "lower(translate(form, 'ёЁ', 'ее'))"
NEW_SEARCH_FORM = "search_norm(form)"

# (table, column, must contain a Russian text)
LANG_MAPS = [
    ("level", "title", True),
    ("topic", "title", True),
    ("topic", "description", False),
    ("lesson", "title", True),
    ("lesson", "objective", False),
    ("grammar_rule", "title", True),
    ("grammar_rule", "explanation", False),
    ("dialogue", "title", True),
    ("exercise", "prompt_explain", False),
    ("exercise", "hint_explain", False),
]

# (index name, table, columns) - each is a strict prefix of a UNIQUE
# constraint on the same table, so the constraint's own index already serves it.
REDUNDANT_INDEXES = [
    ("ix_grammar_rule_level_code", "grammar_rule", ["level_code"]),
    ("ix_sentence_group_id", "sentence", ["group_id"]),
    ("ix_study_group_teacher_id", "study_group", ["teacher_id"]),
    ("ix_topic_level_code", "topic", ["level_code"]),
    ("ix_verb_form_verb_lexeme_id_tense", "verb_form", ["verb_lexeme_id", "tense"]),
    ("ix_attempt_answer_attempt_id", "attempt_answer", ["attempt_id"]),
]
# ix_lexeme_concept_id_lang is handled separately: it is replaced, not dropped.


def _stress_checks(table: str, plain: str, stressed: str) -> list[tuple[str, str]]:
    p, s = f'"{plain}"', f'"{stressed}"'
    return [
        (f"ck_{table}_{plain}_without_stress", f"strpos({p}, chr(769)) = 0"),
        (
            f"ck_{table}_{stressed}_matches",
            f"{s} IS NULL OR replace({s}, chr(769), '') = {p}",
        ),
    ]


STRESS = {
    "lexeme": _stress_checks("lexeme", "form", "stressed_form"),
    "verb_form": _stress_checks("verb_form", "form", "stressed_form"),
    "sentence": _stress_checks("sentence", "text", "stressed_text"),
}
MARKED_TEXT_CHECK = (
    "ck_sentence_marked_text_matches",
    "marked_text IS NULL OR replace(replace(replace(marked_text, '[', ''), "
    "']', ''), chr(769), '') = \"text\"",
)


def upgrade() -> None:
    # 1-2: functions first - the column and the CHECKs below depend on them.
    op.execute(CREATE_SEARCH_NORM)
    op.execute(CREATE_IS_LANG_MAP)

    # 3: lexeme.search_form. The index goes first, then the column.
    op.drop_index("ix_lexeme_search_form_trgm", table_name="lexeme")
    op.drop_column("lexeme", "search_form")
    op.add_column(
        "lexeme",
        sa.Column(
            "search_form",
            sa.Text(),
            sa.Computed(NEW_SEARCH_FORM, persisted=True),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_lexeme_search_form_trgm",
        "lexeme",
        ["search_form"],
        unique=False,
        postgresql_using="gin",
        postgresql_ops={"search_form": "gin_trgm_ops"},
    )

    # 4: lexeme.position. 1 = the main meaning, shown first. No UNIQUE on
    # (concept_id, lang, position): an editor may briefly give two meanings
    # the same number, and that is not a reason to reject the row. Ordering
    # is made deterministic by ORDER BY position, id.
    op.add_column(
        "lexeme",
        sa.Column("position", sa.SmallInteger(), server_default="1", nullable=False),
    )
    op.create_check_constraint(
        op.f("ck_lexeme_position_positive"), "lexeme", "position > 0"
    )
    op.drop_index("ix_lexeme_concept_id_lang", table_name="lexeme")
    op.create_index(
        "ix_lexeme_concept_id_lang_position",
        "lexeme",
        ["concept_id", "lang", "position"],
        unique=False,
    )

    # 5: sentence.marked_text.
    op.add_column("sentence", sa.Column("marked_text", sa.Text(), nullable=True))
    name, cond = MARKED_TEXT_CHECK
    op.create_check_constraint(op.f(name), "sentence", cond)

    # 6: user_account.
    op.add_column(
        "user_account",
        sa.Column("fallback_lang", LANG_CODE, server_default="en", nullable=False),
    )
    op.alter_column(
        "user_account",
        "native_lang",
        type_=sa.Text(),
        existing_nullable=False,
        postgresql_using="native_lang::text",
    )
    op.create_check_constraint(
        op.f("ck_user_account_native_lang_format"),
        "user_account",
        "native_lang ~ '^[a-z]{2,3}$'",
    )
    # Teachers keep explain_lang = 'ru' (their interface is Russian); only a
    # student's explanation language must differ from the language studied.
    op.create_check_constraint(
        op.f("ck_user_account_student_explain_not_target"),
        "user_account",
        "role <> 'student' OR explain_lang <> target_lang",
    )
    op.create_check_constraint(
        op.f("ck_user_account_fallback_not_target"),
        "user_account",
        "fallback_lang <> target_lang",
    )

    # 7: stress consistency.
    for table, checks in STRESS.items():
        for name, cond in checks:
            op.create_check_constraint(op.f(name), table, cond)

    # 8: language maps.
    for table, column, needs_ru in LANG_MAPS:
        op.create_check_constraint(
            op.f(f"ck_{table}_{column}_lang_map"), table, f"is_lang_map({column})"
        )
        if needs_ru:
            op.create_check_constraint(
                op.f(f"ck_{table}_{column}_has_ru"),
                table,
                f"{column} ->> 'ru' IS NOT NULL",
            )

    # 9: redundant indexes.
    for name, table, _cols in REDUNDANT_INDEXES:
        op.drop_index(name, table_name=table)


def downgrade() -> None:
    # Exactly the reverse. No DROP ... CASCADE: a wrong order must fail.
    for name, table, cols in reversed(REDUNDANT_INDEXES):
        op.create_index(name, table, cols, unique=False)

    for table, column, needs_ru in reversed(LANG_MAPS):
        if needs_ru:
            op.drop_constraint(
                op.f(f"ck_{table}_{column}_has_ru"), table, type_="check"
            )
        op.drop_constraint(
            op.f(f"ck_{table}_{column}_lang_map"), table, type_="check"
        )

    for table, checks in reversed(list(STRESS.items())):
        for name, _cond in reversed(checks):
            op.drop_constraint(op.f(name), table, type_="check")

    op.drop_constraint(op.f("ck_user_account_fallback_not_target"), "user_account", type_="check")
    op.drop_constraint(op.f("ck_user_account_student_explain_not_target"), "user_account", type_="check")
    op.drop_constraint(op.f("ck_user_account_native_lang_format"), "user_account", type_="check")
    # Fails loudly if a native_lang outside ru/ar/en/fr has been stored.
    op.alter_column(
        "user_account",
        "native_lang",
        type_=LANG_CODE,
        existing_nullable=False,
        postgresql_using="native_lang::lang_code",
    )
    op.drop_column("user_account", "fallback_lang")

    op.drop_constraint(op.f(MARKED_TEXT_CHECK[0]), "sentence", type_="check")
    op.drop_column("sentence", "marked_text")

    op.drop_index("ix_lexeme_concept_id_lang_position", table_name="lexeme")
    op.create_index(
        "ix_lexeme_concept_id_lang", "lexeme", ["concept_id", "lang"], unique=False
    )
    op.drop_constraint(op.f("ck_lexeme_position_positive"), "lexeme", type_="check")
    op.drop_column("lexeme", "position")

    op.drop_index("ix_lexeme_search_form_trgm", table_name="lexeme")
    op.drop_column("lexeme", "search_form")
    op.add_column(
        "lexeme",
        sa.Column(
            "search_form",
            sa.Text(),
            sa.Computed(OLD_SEARCH_FORM, persisted=True),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_lexeme_search_form_trgm",
        "lexeme",
        ["search_form"],
        unique=False,
        postgresql_using="gin",
        postgresql_ops={"search_form": "gin_trgm_ops"},
    )

    op.execute("DROP FUNCTION is_lang_map(jsonb)")
    op.execute("DROP FUNCTION search_norm(text)")
