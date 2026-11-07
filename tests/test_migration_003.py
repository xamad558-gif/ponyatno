"""Migration 003 (pictures) - behaviour, not just presence.

Runs against a real PostgreSQL 16 after ``alembic upgrade head``. Every test
works inside a transaction that is rolled back, except the two data-safety
tests at the end, which commit on purpose and clean up after themselves.
"""

from __future__ import annotations

import os
import subprocess

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from _safety import safe_test_dsn

DSN = safe_test_dsn()


def alembic(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    env = {**os.environ, "DATABASE_URL": DSN}
    return subprocess.run(
        ["alembic", *args], check=check, env=env, capture_output=True, text=True
    )


@pytest.fixture(scope="module")
def migrated():
    alembic("upgrade", "head")
    engine = create_engine(DSN, future=True)
    yield engine
    engine.dispose()


@pytest.fixture
def tx(migrated):
    with migrated.connect() as conn:
        trans = conn.begin()
        yield conn
        trans.rollback()


def rejected(conn, sql: str, constraint: str, **params) -> None:
    with pytest.raises(IntegrityError) as exc:
        with conn.begin_nested():
            conn.execute(text(sql), params)
    assert constraint in str(exc.value), str(exc.value).splitlines()[0]


def one(conn, sql: str, **params) -> int:
    return conn.execute(text(sql), params).scalar_one()


_n = iter(range(1, 100_000))

ASSET = (
    "INSERT INTO media_asset (storage_key, mime, width, height, alt, source, license, status) "
    "VALUES (:k, :mime, :w, :h, CAST(:alt AS jsonb), :src, :lic, 'draft') RETURNING id"
)


def asset(conn, **over) -> int:
    params = {
        "k": f"img/{next(_n)}.webp", "mime": "image/webp", "w": 1600, "h": 900,
        "alt": '{"en": "A lecture hall", "ar": "قاعة محاضرات"}',
        "src": "photo", "lic": "own photo",
    }
    params.update(over)
    return one(conn, ASSET, **params)


@pytest.fixture
def world(tx):
    """A level, a topic, a lesson, a concept - the things a point can name."""
    author = one(
        tx,
        "INSERT INTO user_account (email, password_hash, full_name, role, "
        "native_lang, ui_lang, explain_lang) "
        "VALUES (:e, 'x', 'Editor', 'editor', 'ru', 'ru', 'ru') RETURNING id",
        e=f"ed{next(_n)}@x.org",
    )
    tx.execute(text("INSERT INTO level (code, title, position) "
                    "VALUES ('a1', '{\"ru\": \"A1\"}', 1)"))
    topic = one(tx, "INSERT INTO topic (level_code, slug, title, position, status) "
                    "VALUES ('a1', 'university', '{\"ru\": \"Университет\"}', 1, 'draft') "
                    "RETURNING id")
    lesson = one(tx, "INSERT INTO lesson (topic_id, slug, title, position, status, author_id) "
                     "VALUES (:t, 'hall', '{\"ru\": \"Аудитория\"}', 1, 'draft', :a) RETURNING id",
                 t=topic, a=author)
    concept = one(tx, "INSERT INTO concept (slug) VALUES (:s) RETURNING id", s=f"board{next(_n)}")
    return {"topic": topic, "lesson": lesson, "concept": concept}


# --- schema shape --------------------------------------------------------------

def test_image_key_is_replaced_by_a_foreign_key(migrated):
    cols = {c["name"] for c in inspect(migrated).get_columns("concept")}
    assert "image_key" not in cols and "image_id" in cols


@pytest.mark.parametrize(
    "table,column",
    [
        ("concept", "image_id"), ("level", "map_image_id"), ("topic", "plan_image_id"),
        ("lesson", "cover_image_id"), ("dialogue_line", "image_id"),
        ("exercise", "image_id"), ("lesson_item", "media_asset_id"),
    ],
)
def test_every_picture_reference_is_a_restrict_foreign_key(migrated, table, column):
    with migrated.connect() as conn:
        action = conn.execute(text("""
            SELECT confdeltype FROM pg_constraint
            WHERE contype = 'f' AND conname = :n
              AND confrelid = 'media_asset'::regclass
        """), {"n": f"fk_{table}_{column}"}).scalar()
    assert action == "r", f"fk_{table}_{column}: expected RESTRICT, got {action!r}"


# --- media_asset ---------------------------------------------------------------

def test_a_valid_picture_is_accepted(tx):
    asset(tx)
    asset(tx, mime="image/svg+xml", w=None, h=None, alt=None, src="illustration",
          lic="CC BY 4.0")


@pytest.mark.parametrize(
    "override,constraint",
    [
        ({"mime": "audio/mpeg"}, "ck_media_asset_mime_valid"),
        ({"src": "internet"}, "ck_media_asset_source_valid"),
        ({"w": 1600, "h": None}, "ck_media_asset_size_pair"),
        ({"w": 0, "h": 900}, "ck_media_asset_size_positive"),
        ({"lic": "   "}, "ck_media_asset_license_not_blank"),
        ({"alt": '{"EN": "x"}'}, "ck_media_asset_alt_lang_map"),
        ({"alt": '"a lecture hall"'}, "ck_media_asset_alt_lang_map"),
    ],
)
def test_a_wrong_picture_is_rejected(tx, override, constraint):
    params = {
        "k": f"img/bad{next(_n)}.webp", "mime": "image/webp", "w": 1600, "h": 900,
        "alt": '{"en": "x"}', "src": "photo", "lic": "own photo",
    }
    params.update(override)
    rejected(tx, ASSET, constraint, **params)


def test_one_file_is_one_row(tx):
    asset(tx, k="img/hall.webp")
    rejected(tx, ASSET, "uq_media_asset_storage_key", k="img/hall.webp",
             mime="image/webp", w=1, h=1, alt=None, src="photo", lic="own photo")


# --- image_spot ----------------------------------------------------------------

SPOT = ("INSERT INTO image_spot (asset_id, position, x, y, concept_id, topic_id, lesson_id) "
        "VALUES (:a, :p, :x, :y, :c, :t, :l)")


def test_one_table_serves_scene_map_and_plan(tx, world):
    scene, campus, plan = asset(tx), asset(tx), asset(tx)
    tx.execute(text(SPOT), dict(a=scene, p=1, x=40, y=35.5, c=world["concept"], t=None, l=None))
    tx.execute(text(SPOT), dict(a=campus, p=1, x=10, y=90, c=None, t=world["topic"], l=None))
    tx.execute(text(SPOT), dict(a=plan, p=1, x=0, y=100, c=None, t=None, l=world["lesson"]))


@pytest.mark.parametrize(
    "refs,constraint",
    [
        ({"c": None, "t": None, "l": None}, "ck_image_spot_exactly_one_ref"),
        ({"c": "concept", "t": "topic", "l": None}, "ck_image_spot_exactly_one_ref"),
    ],
)
def test_a_point_names_exactly_one_thing(tx, world, refs, constraint):
    a = asset(tx)
    params = {k: (world[v] if v else None) for k, v in
              {"c": refs["c"], "t": refs["t"], "l": refs["l"]}.items()}
    rejected(tx, SPOT, constraint, a=a, p=1, x=1, y=1, **params)


@pytest.mark.parametrize("x,y,constraint", [
    (101, 50, "ck_image_spot_x_percent"),
    (50, -1, "ck_image_spot_y_percent"),
])
def test_a_point_stays_on_the_picture(tx, world, x, y, constraint):
    rejected(tx, SPOT, constraint, a=asset(tx), p=1, x=x, y=y,
             c=world["concept"], t=None, l=None)


def test_point_numbers_do_not_repeat_on_one_picture(tx, world):
    a = asset(tx)
    tx.execute(text(SPOT), dict(a=a, p=1, x=1, y=1, c=world["concept"], t=None, l=None))
    rejected(tx, SPOT, "uq_image_spot_asset_id_position",
             a=a, p=1, x=2, y=2, c=world["concept"], t=None, l=None)


def test_points_go_with_their_picture_but_a_used_picture_stays(tx, world):
    loose = asset(tx)
    tx.execute(text(SPOT), dict(a=loose, p=1, x=1, y=1, c=world["concept"], t=None, l=None))
    tx.execute(text("DELETE FROM media_asset WHERE id = :a"), {"a": loose})
    assert one(tx, "SELECT count(*) FROM image_spot WHERE asset_id = :a", a=loose) == 0

    used = asset(tx)
    tx.execute(text("UPDATE concept SET image_id = :a WHERE id = :c"),
               {"a": used, "c": world["concept"]})
    rejected(tx, "DELETE FROM media_asset WHERE id = :a", "fk_concept_image_id", a=used)


def test_a_concept_named_on_a_picture_cannot_be_deleted(tx, world):
    tx.execute(text(SPOT), dict(a=asset(tx), p=1, x=1, y=1, c=world["concept"], t=None, l=None))
    rejected(tx, "DELETE FROM concept WHERE id = :c", "fk_image_spot_concept_id",
             c=world["concept"])


# --- dialogue_line -------------------------------------------------------------

def _line(tx, world):
    dialogue = one(tx, "INSERT INTO dialogue (topic_id, slug, title, level_code, status) "
                       "VALUES (:t, :s, '{\"ru\": \"В деканате\"}', 'a1', 'draft') RETURNING id",
                   t=world["topic"], s=f"d{next(_n)}")
    sentence = one(tx, "INSERT INTO sentence (group_id, lang, text, status) "
                       "VALUES (nextval('sentence_group_seq'), 'ru', 'Здравствуйте!', 'draft') "
                       "RETURNING id")
    return dialogue, sentence


LINE = ("INSERT INTO dialogue_line (dialogue_id, sentence_id, speaker, position, "
        "image_id, speaker_x, speaker_y) VALUES (:d, :s, 'A', :p, :i, :x, :y)")


def test_a_line_may_show_a_scene_and_the_speaker(tx, world):
    d, s = _line(tx, world)
    tx.execute(text(LINE), dict(d=d, s=s, p=1, i=asset(tx), x=62, y=30))
    tx.execute(text(LINE), dict(d=d, s=s, p=2, i=None, x=None, y=None))    # optional


@pytest.mark.parametrize("with_image,x,y,constraint", [
    (True, 62, None, "ck_dialogue_line_speaker_point_pair"),
    (False, 62, 30, "ck_dialogue_line_speaker_point_needs_image"),
    (True, 120, 30, "ck_dialogue_line_speaker_x_percent"),
])
def test_a_speaker_point_needs_both_coordinates_and_a_picture(tx, world, with_image, x, y, constraint):
    d, s = _line(tx, world)
    rejected(tx, LINE, constraint, d=d, s=s, p=1,
             i=asset(tx) if with_image else None, x=x, y=y)


# --- lesson_item 'scene' -------------------------------------------------------

ITEM = ("INSERT INTO lesson_item (lesson_id, item_type, position, media_asset_id, lexeme_id) "
        "VALUES (:l, :t, :p, :m, :x)")


def test_a_scene_item_points_at_a_picture(tx, world):
    tx.execute(text(ITEM), dict(l=world["lesson"], t="scene", p=1, m=asset(tx), x=None))


def test_a_scene_item_must_point_at_a_picture_and_only_a_picture(tx, world):
    lexeme = one(tx, "INSERT INTO lexeme (concept_id, lang, form, pos) "
                     "VALUES (:c, 'ru', 'доска', 'noun') RETURNING id", c=world["concept"])
    pic = asset(tx)
    rejected(tx, ITEM, "ck_lesson_item_type_matches_ref",
             l=world["lesson"], t="scene", p=1, m=None, x=lexeme)
    rejected(tx, ITEM, "ck_lesson_item_type_matches_ref",
             l=world["lesson"], t="vocabulary", p=2, m=pic, x=None)
    rejected(tx, ITEM, "ck_lesson_item_exactly_one_ref",
             l=world["lesson"], t="scene", p=3, m=pic, x=lexeme)


# --- exercise 'locate' ---------------------------------------------------------

EXERCISE = ("INSERT INTO exercise (kind, answer_mode, level_code, image_id, payload, correct, "
            "source, status) VALUES (:k, 'client', 'a1', :i, CAST(:pl AS jsonb), "
            "CAST(:c AS jsonb), 'authored', 'draft')")


def test_a_locate_exercise_names_its_picture(tx, world):
    pic = asset(tx)
    tx.execute(text(EXERCISE), dict(k="locate", i=pic, pl='{"spots": [1, 2, 3]}', c='{"spot": 2}'))
    rejected(tx, EXERCISE, "ck_exercise_locate_needs_image",
             k="locate", i=None, pl='{"spots": [1]}', c='{"spot": 1}')
    # Other kinds may use a picture too, but need not.
    tx.execute(text(EXERCISE), dict(k="mcq", i=None, pl='{"options": []}', c='{"id": "a"}'))


def test_a_locate_answer_fits_the_existing_answer_column(tx):
    """The learner tables are not changed by 003: a point number is just
    another jsonb answer."""
    assert one(tx, "SELECT data_type FROM information_schema.columns "
                   "WHERE table_name = 'attempt_answer' AND column_name = 'answer'") == "jsonb"


# --- data safety: committed on purpose, cleaned up -----------------------------

def test_downgrade_refuses_while_pictures_exist(migrated):
    with migrated.begin() as conn:
        pic = asset(conn, k="img/keep-me.webp")
    try:
        result = alembic("downgrade", "002_search_lang_integrity", check=False)
        assert result.returncode != 0
        assert "media_asset holds pictures" in result.stderr
        with migrated.connect() as conn:
            assert conn.execute(text("SELECT count(*) FROM media_asset")).scalar() == 1
    finally:
        with migrated.begin() as conn:
            conn.execute(text("DELETE FROM media_asset WHERE id = :a"), {"a": pic})
        alembic("upgrade", "head")


def test_upgrade_refuses_to_drop_an_image_key_in_use(migrated):
    alembic("downgrade", "002_search_lang_integrity")
    try:
        with migrated.begin() as conn:
            conn.execute(text("INSERT INTO concept (slug, image_key) "
                              "VALUES ('old-picture', 'img/window.jpg')"))
        result = alembic("upgrade", "head", check=False)
        assert result.returncode != 0
        assert "concept.image_key is in use" in result.stderr
    finally:
        with migrated.begin() as conn:
            conn.execute(text("DELETE FROM concept WHERE slug = 'old-picture'"))
        alembic("upgrade", "head")
