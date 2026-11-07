"""003_images - pictures as rows: media_asset, image_spot and the columns
that point at them.

Revision ID: 003_images
Revises: 002_search_lang_integrity
Create Date: -

Issued BEFORE any content is entered. ``concept.image_key`` is replaced, not
converted: a bare storage key carries no alt text and no license, so there
is nothing to carry over - and the migration refuses to run if some row
already has one, instead of silently dropping it.

What it does, in the order it does it:

  1  media_asset          one picture: storage key, type, size, alt text per
                          translation language, source, license, status.
  2  image_spot           a numbered point on a picture -> exactly one of
                          concept / topic / lesson (scene word, map place,
                          plan room).
  3  concept.image_id     replaces image_key.
  4  level.map_image_id, topic.plan_image_id, lesson.cover_image_id
  5  dialogue_line        image_id + speaker_x / speaker_y.
  6  lesson_item          item_type 'scene' + media_asset_id; the two Д-03
                          CHECKs are rebuilt to include it.
  7  exercise             kind 'locate' + image_id, required for 'locate'.

Not here, on purpose: cropping (a cut-out is its own file, Д-43); audio
(stays in audio_key); the rule "a published lesson needs an English alt for
every picture" and "a scene point must name a concept of the same lesson" -
both read other tables, so they live in the service layer (Д-15).

The learner tables are untouched: a 'locate' answer is a point number in
attempt_answer.answer (jsonb), and a review card reaches the picture through
lexeme -> concept.image_id.

Downgrade is the exact reverse, uses no CASCADE, and refuses to drop
pictures that content already points at.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "003_images"
down_revision = "002_search_lang_integrity"
branch_labels = None
depends_on = None

# --- value sets, frozen here as they were at this revision ------------------
# Migrations must not import the live enums: a later value added to
# constants.py would silently change what this old revision builds.
MIMES = ("image/jpeg", "image/png", "image/webp", "image/svg+xml")
SOURCES = ("photo", "illustration", "ai_generated")
PUBLISH = ("draft", "published")

ITEM_TYPES_002 = ("vocabulary", "verb", "sentence", "grammar", "dialogue", "exercise")
ITEM_TYPES_003 = (*ITEM_TYPES_002, "scene")
KINDS_002 = ("mcq", "fill_blank", "match", "order", "listen", "conjugation")
KINDS_003 = (*KINDS_002, "locate")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _percent(column: str) -> str:
    return f"{column} IS NULL OR ({column} >= 0 AND {column} <= 100)"


EXACTLY_ONE_REF_002 = (
    "num_nonnulls(lexeme_id, sentence_id, grammar_rule_id, "
    "dialogue_id, exercise_id) = 1"
)
EXACTLY_ONE_REF_003 = (
    "num_nonnulls(lexeme_id, sentence_id, grammar_rule_id, "
    "dialogue_id, exercise_id, media_asset_id) = 1"
)
TYPE_MATCHES_REF_002 = (
    "(item_type IN ('vocabulary', 'verb') AND lexeme_id IS NOT NULL) "
    "OR (item_type = 'sentence' AND sentence_id IS NOT NULL) "
    "OR (item_type = 'grammar'  AND grammar_rule_id IS NOT NULL) "
    "OR (item_type = 'dialogue' AND dialogue_id IS NOT NULL) "
    "OR (item_type = 'exercise' AND exercise_id IS NOT NULL)"
)
TYPE_MATCHES_REF_003 = (
    TYPE_MATCHES_REF_002 + " OR (item_type = 'scene'    AND media_asset_id IS NOT NULL)"
)

# (table, column) of every plain picture reference added in 3-5 and 7.
PICTURE_REFS = [
    ("concept", "image_id"),
    ("level", "map_image_id"),
    ("topic", "plan_image_id"),
    ("lesson", "cover_image_id"),
    ("dialogue_line", "image_id"),
    ("exercise", "image_id"),
]


def _refuse_if_any(sql: str, message: str) -> None:
    count = op.get_bind().execute(sa.text(sql)).scalar()
    if count:
        raise RuntimeError(f"{message} ({count} row(s)). Nothing was changed.")


def _rebuild_check(table: str, name: str, condition: str) -> None:
    op.drop_constraint(op.f(name), table, type_="check")
    op.create_check_constraint(op.f(name), table, condition)


def upgrade() -> None:
    _refuse_if_any(
        "SELECT count(*) FROM concept WHERE image_key IS NOT NULL",
        "concept.image_key is in use; move those pictures into media_asset first",
    )

    # 1: media_asset.
    op.create_table(
        "media_asset",
        sa.Column("storage_key", sa.Text(), nullable=False),
        sa.Column("mime", sa.Text(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("alt", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("license", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(_in("mime", MIMES), name=op.f("ck_media_asset_mime_valid")),
        sa.CheckConstraint(_in("source", SOURCES), name=op.f("ck_media_asset_source_valid")),
        sa.CheckConstraint(_in("status", PUBLISH), name=op.f("ck_media_asset_status_valid")),
        sa.CheckConstraint("(width IS NULL) = (height IS NULL)", name=op.f("ck_media_asset_size_pair")),
        sa.CheckConstraint("width IS NULL OR (width > 0 AND height > 0)", name=op.f("ck_media_asset_size_positive")),
        sa.CheckConstraint("length(btrim(license)) > 0", name=op.f("ck_media_asset_license_not_blank")),
        sa.CheckConstraint("is_lang_map(alt)", name=op.f("ck_media_asset_alt_lang_map")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_media_asset")),
        sa.UniqueConstraint("storage_key", name=op.f("uq_media_asset_storage_key")),
    )

    # 2: image_spot.
    op.create_table(
        "image_spot",
        sa.Column("asset_id", sa.BigInteger(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("x", sa.Numeric(5, 2), nullable=False),
        sa.Column("y", sa.Numeric(5, 2), nullable=False),
        sa.Column("concept_id", sa.BigInteger(), nullable=True),
        sa.Column("topic_id", sa.BigInteger(), nullable=True),
        sa.Column("lesson_id", sa.BigInteger(), nullable=True),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("position > 0", name=op.f("ck_image_spot_position_positive")),
        sa.CheckConstraint(_percent("x"), name=op.f("ck_image_spot_x_percent")),
        sa.CheckConstraint(_percent("y"), name=op.f("ck_image_spot_y_percent")),
        sa.CheckConstraint(
            "num_nonnulls(concept_id, topic_id, lesson_id) = 1",
            name=op.f("ck_image_spot_exactly_one_ref"),
        ),
        sa.ForeignKeyConstraint(["asset_id"], ["media_asset.id"], name=op.f("fk_image_spot_asset_id"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["concept_id"], ["concept.id"], name=op.f("fk_image_spot_concept_id"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["topic_id"], ["topic.id"], name=op.f("fk_image_spot_topic_id"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["lesson_id"], ["lesson.id"], name=op.f("fk_image_spot_lesson_id"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_image_spot")),
        sa.UniqueConstraint("asset_id", "position", name=op.f("uq_image_spot_asset_id_position")),
    )
    op.create_index("ix_image_spot_concept_id", "image_spot", ["concept_id"], unique=False)
    op.create_index("ix_image_spot_topic_id", "image_spot", ["topic_id"], unique=False)
    op.create_index("ix_image_spot_lesson_id", "image_spot", ["lesson_id"], unique=False)

    # 3-5, 7 (columns): every plain picture reference.
    op.drop_column("concept", "image_key")
    for table, column in PICTURE_REFS:
        op.add_column(table, sa.Column(column, sa.BigInteger(), nullable=True))
        op.create_foreign_key(
            op.f(f"fk_{table}_{column}"), table, "media_asset",
            [column], ["id"], ondelete="RESTRICT",
        )
        op.create_index(f"ix_{table}_{column}", table, [column], unique=False)

    # 5: the speaker's point on the dialogue scene.
    op.add_column("dialogue_line", sa.Column("speaker_x", sa.Numeric(5, 2), nullable=True))
    op.add_column("dialogue_line", sa.Column("speaker_y", sa.Numeric(5, 2), nullable=True))
    op.create_check_constraint(
        op.f("ck_dialogue_line_speaker_point_pair"), "dialogue_line",
        "(speaker_x IS NULL) = (speaker_y IS NULL)",
    )
    op.create_check_constraint(
        op.f("ck_dialogue_line_speaker_point_needs_image"), "dialogue_line",
        "speaker_x IS NULL OR image_id IS NOT NULL",
    )
    op.create_check_constraint(
        op.f("ck_dialogue_line_speaker_x_percent"), "dialogue_line", _percent("speaker_x")
    )
    op.create_check_constraint(
        op.f("ck_dialogue_line_speaker_y_percent"), "dialogue_line", _percent("speaker_y")
    )

    # 6: lesson_item 'scene'.
    op.add_column("lesson_item", sa.Column("media_asset_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key(
        op.f("fk_lesson_item_media_asset_id"), "lesson_item", "media_asset",
        ["media_asset_id"], ["id"], ondelete="RESTRICT",
    )
    op.create_index("ix_lesson_item_media_asset_id", "lesson_item", ["media_asset_id"], unique=False)
    _rebuild_check("lesson_item", "ck_lesson_item_item_type_valid", _in("item_type", ITEM_TYPES_003))
    _rebuild_check("lesson_item", "ck_lesson_item_exactly_one_ref", EXACTLY_ONE_REF_003)
    _rebuild_check("lesson_item", "ck_lesson_item_type_matches_ref", TYPE_MATCHES_REF_003)

    # 7: exercise 'locate'.
    _rebuild_check("exercise", "ck_exercise_kind_valid", _in("kind", KINDS_003))
    op.create_check_constraint(
        op.f("ck_exercise_locate_needs_image"), "exercise",
        "kind <> 'locate' OR image_id IS NOT NULL",
    )


def downgrade() -> None:
    # Exactly the reverse. No CASCADE: a wrong order, or content that still
    # uses a picture, must fail loudly.
    _refuse_if_any(
        "SELECT count(*) FROM media_asset",
        "media_asset holds pictures; 002 has nowhere to keep them",
    )

    op.drop_constraint(op.f("ck_exercise_locate_needs_image"), "exercise", type_="check")
    _rebuild_check("exercise", "ck_exercise_kind_valid", _in("kind", KINDS_002))

    _rebuild_check("lesson_item", "ck_lesson_item_type_matches_ref", TYPE_MATCHES_REF_002)
    _rebuild_check("lesson_item", "ck_lesson_item_exactly_one_ref", EXACTLY_ONE_REF_002)
    _rebuild_check("lesson_item", "ck_lesson_item_item_type_valid", _in("item_type", ITEM_TYPES_002))
    op.drop_index("ix_lesson_item_media_asset_id", table_name="lesson_item")
    op.drop_constraint(op.f("fk_lesson_item_media_asset_id"), "lesson_item", type_="foreignkey")
    op.drop_column("lesson_item", "media_asset_id")

    for name in (
        "ck_dialogue_line_speaker_y_percent",
        "ck_dialogue_line_speaker_x_percent",
        "ck_dialogue_line_speaker_point_needs_image",
        "ck_dialogue_line_speaker_point_pair",
    ):
        op.drop_constraint(op.f(name), "dialogue_line", type_="check")
    op.drop_column("dialogue_line", "speaker_y")
    op.drop_column("dialogue_line", "speaker_x")

    for table, column in reversed(PICTURE_REFS):
        op.drop_index(f"ix_{table}_{column}", table_name=table)
        op.drop_constraint(op.f(f"fk_{table}_{column}"), table, type_="foreignkey")
        op.drop_column(table, column)
    op.add_column("concept", sa.Column("image_key", sa.Text(), nullable=True))

    op.drop_index("ix_image_spot_lesson_id", table_name="image_spot")
    op.drop_index("ix_image_spot_topic_id", table_name="image_spot")
    op.drop_index("ix_image_spot_concept_id", table_name="image_spot")
    op.drop_table("image_spot")
    op.drop_table("media_asset")
