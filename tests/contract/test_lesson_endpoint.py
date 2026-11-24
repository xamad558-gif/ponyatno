"""Contract tests for ``GET /content/lessons/{id}`` (contract §9).

Fixed rows in the test database, checked by schema, order and the values that
matter. URLs change, so media generation is replaced and only ``asset_id`` is
asserted. Comparing whole JSON documents would fail daily for no reason.
"""

from __future__ import annotations

import json
import os
import subprocess
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import jwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session

from _safety import safe_test_dsn
from old_consumer import OldLesson
from server.content.api import v1, v2
from server.content.schemas import LessonResponse, LessonResponseV1
from server.core.db import get_session
from server.core.errors import install_error_handlers
from server.core.settings import Settings, get_settings
from server.core.storage import get_media_urls

DSN = safe_test_dsn()
SECRET = "s" * 40


class FakeMedia:
    def url(self, key: str, asset_id: str) -> str:
        return f"https://media.test/{asset_id}"


@pytest.fixture(scope="module")
def engine():
    subprocess.run(
        ["alembic", "upgrade", "head"],
        check=True,
        capture_output=True,
        env={**os.environ, "DATABASE_URL": DSN},
    )
    eng = create_engine(DSN, future=True)
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine):
    with engine.connect() as conn:
        trans = conn.begin()
        yield conn
        trans.rollback()


@pytest.fixture
def client(db):
    app = FastAPI()
    install_error_handlers(app)
    app.include_router(v1)
    app.include_router(v2)

    def session():
        with Session(bind=db, join_transaction_mode="create_savepoint") as s:
            yield s

    app.dependency_overrides[get_session] = session
    app.dependency_overrides[get_media_urls] = FakeMedia
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, database_url=DSN, jwt_secret=SECRET
    )
    return TestClient(app, raise_server_exceptions=False)


def one(db, sql: str, **params):
    return db.execute(text(sql), params).scalar_one()


def user(db, slug: str, role: str, explain: str, fallback: str = "en") -> int:
    return one(
        db,
        "INSERT INTO user_account (email, password_hash, full_name, role, native_lang, "
        "ui_lang, explain_lang, fallback_lang) VALUES (:e, 'x', :e, :r, 'ar', :x, :x, :f) "
        "RETURNING id",
        e=f"{slug}@x.org", r=role, x=explain, f=fallback,
    )


def token(user_id: int) -> dict:
    value = jwt.encode(
        {"sub": str(user_id), "exp": datetime.now(UTC) + timedelta(minutes=5)},
        SECRET, algorithm="HS256",
    )
    return {"Authorization": f"Bearer {value}"}


def word(db, concept: int, lang: str, form: str, pos: str = "noun", position: int = 1, **extra) -> int:
    columns = ["concept_id", "lang", "form", "pos", "position", *extra]
    names = ", ".join(columns)
    values = ", ".join(f":{c}" for c in columns)
    return one(
        db,
        f"INSERT INTO lexeme ({names}) VALUES ({values}) RETURNING id",
        concept_id=concept, lang=lang, form=form, pos=pos, position=position, **extra,
    )


def sentence_group(db, **texts: str) -> dict[str, int]:
    group = one(db, "SELECT nextval('sentence_group_seq')")
    return {
        lang: one(
            db,
            "INSERT INTO sentence (group_id, lang, text, status) "
            "VALUES (:g, :l, :t, 'published') RETURNING id",
            g=group, l=lang, t=body,
        )
        for lang, body in texts.items()
    }


def add_item(db, lesson: int, item_type: str, position: int, column: str, ref: int, options=None) -> int:
    return one(
        db,
        f"INSERT INTO lesson_item (lesson_id, item_type, position, {column}, options) "
        "VALUES (:l, :t, :p, :r, CAST(:o AS jsonb)) RETURNING id",
        l=lesson, t=item_type, p=position, r=ref,
        o=json.dumps(options) if options is not None else None,
    )


@pytest.fixture
def world(db):
    editor = user(db, "editor", "editor", "ru")
    db.execute(text(
        "INSERT INTO level (code, title, position) "
        "VALUES ('a1', '{\"ru\": \"A1\", \"ar\": \"المستوى A1\", \"en\": \"Level A1\"}', 1)"
    ))
    topic = one(
        db,
        "INSERT INTO topic (level_code, slug, title, position, status) VALUES ('a1', 'university', "
        "'{\"ru\": \"Университет\", \"ar\": \"الجامعة\", \"en\": \"University\"}', 1, 'published') "
        "RETURNING id",
    )
    cover = one(
        db,
        "INSERT INTO media_asset (storage_key, mime, width, height, alt, source, license, status) "
        "VALUES ('private/cover.webp', 'image/webp', 1600, 900, "
        "'{\"en\": \"A lecture hall\"}', 'photo', 'own', 'published') RETURNING id",
    )
    lesson = one(
        db,
        "INSERT INTO lesson (topic_id, slug, title, objective, position, status, revision, "
        "author_id, published_at, cover_image_id) VALUES (:t, 'in-university', "
        "'{\"ru\": \"В университете\", \"ar\": \"في الجامعة\", \"en\": \"At university\"}', "
        "'{\"en\": \"Basic words\", \"ar\": \"كلمات أساسية\"}', "
        "1, 'published', 3, :a, '2026-10-15 12:00:00+00', :c) RETURNING id",
        t=topic, a=editor, c=cover,
    )

    teacher = one(db, "INSERT INTO concept (slug, image_id) VALUES ('teacher', :i) RETURNING id", i=cover)
    noun = word(db, teacher, "ru", "преподаватель", stressed_form="преподава́тель", gender="m",
                audio_key="private/teacher.mp3")
    main_ar = word(db, teacher, "ar", "مدرّس")
    second_ar = word(db, teacher, "ar", "أستاذ جامعي", position=2)
    word(db, teacher, "en", "teacher")

    example = sentence_group(db, ru="Наш преподаватель объясняет.", ar="مدرّسنا يشرح.", en="Our teacher explains.")
    db.execute(text("INSERT INTO lexeme_sentence (lexeme_id, sentence_id, role) VALUES (:l, :s, 'target')"),
               {"l": noun, "s": example["ru"]})

    study = one(db, "INSERT INTO concept (slug) VALUES ('to-study') RETURNING id")
    verb = word(db, study, "ru", "учиться", "verb")
    word(db, study, "en", "to study", "verb")
    pair_concept = one(db, "INSERT INTO concept (slug) VALUES ('to-learn') RETURNING id")
    pair = word(db, pair_concept, "ru", "научиться", "verb")
    db.execute(text("INSERT INTO verb_profile (lexeme_id, aspect, aspect_pair_id, reflexive) "
                    "VALUES (:l, 'нсв', :p, true)"), {"l": verb, "p": pair})
    db.execute(text(
        "INSERT INTO verb_form (verb_lexeme_id, tense, person, number, gender, form) VALUES "
        "(:l, 'present', 1, 'sg', NULL, 'учусь'), (:l, 'present', 2, 'sg', NULL, 'учишься'), "
        "(:l, 'present', 3, 'sg', NULL, 'учится'), (:l, 'past', NULL, 'sg', 'f', 'училась')"
    ), {"l": verb})

    plain = sentence_group(db, ru="Я учусь в университете.", ar="أدرس في الجامعة.")

    db.execute(text(
        "INSERT INTO grammar_rule (code, level_code, title, explanation, position, status) "
        "VALUES ('prep_case', 'a1', '{\"ru\": \"Предложный падеж\", \"en\": \"Prepositional\"}', "
        "'{\"en\": \"Use **в**.\"}', 1, 'published')"
    ))
    rule = one(db, "SELECT id FROM grammar_rule WHERE code = 'prep_case'")

    dialogue = one(
        db,
        "INSERT INTO dialogue (topic_id, slug, title, level_code, status, audio_key) VALUES "
        "(:t, 'dean', '{\"ru\": \"В деканате\", \"ar\": \"في العمادة\"}', 'a1', 'published', "
        "'private/dialogue.mp3') RETURNING id",
        t=topic,
    )
    spoken = sentence_group(db, ru="Здравствуйте!", ar="مرحبًا!")
    db.execute(text(
        "INSERT INTO dialogue_line (dialogue_id, sentence_id, speaker, position, image_id, "
        "speaker_x, speaker_y) VALUES (:d, :s, 'Студент', 1, :i, 62, 30)"
    ), {"d": dialogue, "s": spoken["ru"], "i": cover})

    client_ex = one(
        db,
        "INSERT INTO exercise (kind, answer_mode, level_code, lesson_id, grammar_code, prompt_target, "
        "prompt_explain, hint_explain, payload, correct, source, status) VALUES ('mcq', 'client', 'a1', "
        ":l, 'prep_case', 'Я ___ в университете.', '{\"en\": \"Choose\", \"ar\": \"اختر\"}', "
        "'{\"en\": \"Think\"}', "
        "'{\"options\": [{\"id\": \"a\", \"text\": \"учусь\", \"correct\": true, \"feedback\": \"Да\"}, "
        "{\"id\": \"b\", \"text\": \"учишься\", \"feedback\": \"Нет\"}]}', "
        "'{\"id\": \"a\"}', 'authored', 'published') RETURNING id",
        l=lesson,
    )
    server_ex = one(
        db,
        "INSERT INTO exercise (kind, answer_mode, level_code, lesson_id, payload, correct, source, status) "
        "VALUES ('mcq', 'server', 'a1', :l, '{\"options\": [{\"id\": \"a\", \"text\": \"да\", "
        "\"correct\": true}, {\"id\": \"b\", \"text_explain\": {\"ar\": \"لا\", \"en\": \"no\"}}]}', "
        "'{\"id\": \"a\"}', 'authored', 'published') RETURNING id",
        l=lesson,
    )
    picture = one(
        db,
        "INSERT INTO media_asset (storage_key, mime, width, height, alt, source, license, status) "
        "VALUES ('private/hall.webp', 'image/webp', 1600, 900, "
        "'{\"en\": \"A hall\", \"ar\": \"قاعة\"}', 'photo', 'own', 'published') RETURNING id",
    )
    db.execute(text(
        "INSERT INTO image_spot (asset_id, position, x, y, concept_id) VALUES "
        "(:a, 1, 40, 35.5, :c), (:a, 2, 71, 20, :s), (:a, 3, 10, 10, :c)"
    ), {"a": picture, "c": teacher, "s": study})
    locate_ex = one(
        db,
        "INSERT INTO exercise (kind, answer_mode, level_code, lesson_id, image_id, prompt_target, "
        "payload, correct, source, status) VALUES ('locate', 'client', 'a1', :l, :i, 'Где доска?', "
        "'{\"spots\": [1, 2]}', '{\"spot\": 2}', 'authored', 'published') RETURNING id",
        l=lesson, i=picture,
    )

    ids = dict(
        scene=add_item(db, lesson, "scene", 1, "media_asset_id", picture),
        vocabulary=add_item(db, lesson, "vocabulary", 2, "lexeme_id", noun),
        verb=add_item(db, lesson, "verb", 3, "lexeme_id", verb,
                      {"tenses": ["present"], "persons": [1, 2], "numbers": ["sg"]}),
        sentence=add_item(db, lesson, "sentence", 4, "sentence_id", plain["ru"],
                          {"grammar_code": "prep_case"}),
        grammar=add_item(db, lesson, "grammar", 5, "grammar_rule_id", rule),
        dialogue=add_item(db, lesson, "dialogue", 6, "dialogue_id", dialogue),
        exercise=add_item(db, lesson, "exercise", 7, "exercise_id", client_ex),
        server=add_item(db, lesson, "exercise", 8, "exercise_id", server_ex),
        locate=add_item(db, lesson, "exercise", 9, "exercise_id", locate_ex),
    )
    return SimpleNamespace(
        lesson=lesson, topic=topic, noun=noun, verb=verb, pair=pair, main_ar=main_ar,
        second_ar=second_ar, picture=picture, cover=cover, items=ids,
        arabic=user(db, "amina", "student", "ar"),
        french=user(db, "jean", "student", "fr"),
        english=user(db, "sam", "student", "en"),
        editor=editor,
    )


def v2_path(lesson: int) -> str:
    return f"/api/v2/content/lessons/{lesson}"


def v1_path(lesson: int) -> str:
    return f"/api/v1/content/lessons/{lesson}"


def fetch(client, world, who=None, path=None, **params) -> dict:
    response = client.get(
        path or v2_path(world.lesson),
        headers=token(who or world.arabic),
        params=params,
    )
    assert response.status_code == 200, response.text
    return response.json()


def item(body: dict, item_id: int) -> dict:
    return next(i for i in body["items"] if i["item_id"] == item_id)


def missing(body: dict) -> list[tuple]:
    return [
        (m["item_id"], m["field"], m["used_lang"]) for m in body["lang"]["missing_explanations"]
    ]


# --- shape and order ---------------------------------------------------------------

def test_v2_matches_the_contract_model(client, world):
    body = fetch(client, world)
    LessonResponse.model_validate(body)
    assert body["lesson_id"] == world.lesson
    assert body["revision"] == 3
    assert body["published_at"] == "2026-10-15T12:00:00Z"


def test_every_item_type_comes_back_in_position_order(client, world):
    body = fetch(client, world)
    assert [i["position"] for i in body["items"]] == list(range(1, 10))
    assert [i["type"] for i in body["items"]] == [
        "scene", "vocabulary", "verb", "sentence", "grammar", "dialogue",
        "exercise", "exercise", "exercise",
    ]


def test_titles_carry_their_language(client, world):
    body = fetch(client, world)
    assert body["title_target"] == "В университете"
    assert body["title_explain"] == "في الجامعة"
    assert body["level"] == {"code": "a1", "title_target": "A1", "title_explain": "المستوى A1"}
    assert body["topic"]["title_explain"] == "الجامعة"


# --- items -------------------------------------------------------------------------

def test_vocabulary_lists_meanings_in_position_order(client, world):
    entry = item(fetch(client, world), world.items["vocabulary"])
    assert entry["lexeme"]["stressed_form"] == "преподава́тель"
    assert [e["lexeme_id"] for e in entry["explanations"]] == [world.main_ar, world.second_ar]
    assert entry["image"]["asset_id"] == f"img_{world.cover}"


def test_vocabulary_examples_mark_their_word(client, world):
    entry = item(fetch(client, world), world.items["vocabulary"])
    example = entry["examples"][0]
    assert example["target"]["text"] == "Наш преподаватель объясняет."
    assert example["explain"]["text"] == "مدرّسنا يشرح."
    assert example["target_lexeme_id"] == world.noun


def test_a_draft_example_stays_hidden(client, world, db):
    db.execute(text("UPDATE sentence SET status = 'draft' WHERE text = 'Наш преподаватель объясняет.'"))
    entry = item(fetch(client, world), world.items["vocabulary"])
    assert entry["examples"] == []


def test_verb_forms_follow_lesson_item_options(client, world):
    entry = item(fetch(client, world), world.items["verb"])
    assert [f["form"] for f in entry["forms"]] == ["учусь", "учишься"]
    assert entry["tenses_in_lesson"] == ["present"]
    assert entry["profile"]["aspect_pair"] == {"lexeme_id": world.pair, "form": "научиться"}


def test_no_options_means_every_form(client, world, db):
    db.execute(text("UPDATE lesson_item SET options = NULL WHERE id = :i"), {"i": world.items["verb"]})
    entry = item(fetch(client, world), world.items["verb"])
    assert [f["form"] for f in entry["forms"]] == ["учусь", "учишься", "учится", "училась"]
    assert entry["tenses_in_lesson"] == ["present", "past"]


def test_a_sentence_comes_with_its_translation(client, world):
    entry = item(fetch(client, world), world.items["sentence"])
    assert entry["target"]["text"] == "Я учусь в университете."
    assert entry["explain"]["text"] == "أدرس في الجامعة."
    assert entry["grammar_code"] == "prep_case"


def test_a_dialogue_is_expanded_with_its_lines(client, world):
    entry = item(fetch(client, world), world.items["dialogue"])
    line = entry["lines"][0]
    assert line["speaker"] == "Студент"
    assert line["explain"]["text"] == "مرحبًا!"
    assert line["speaker_point"] == {"x": 62.0, "y": 30.0}
    assert entry["audio"]["asset_id"].startswith("aud_")


def test_a_scene_names_each_spot_in_the_student_language(client, world):
    entry = item(fetch(client, world), world.items["scene"])
    assert entry["image"]["alt_explain"] == "قاعة"
    assert [s["position"] for s in entry["spots"]] == [1, 2, 3]
    assert entry["spots"][0]["form"] == "преподаватель"
    assert entry["spots"][0]["explain"] == "مدرّس"


def test_locate_offers_only_the_listed_spots(client, world):
    entry = item(fetch(client, world), world.items["locate"])
    assert [s["position"] for s in entry["spots"]] == [1, 2]
    assert entry["validation"] == {"correct_spot": 2}
    assert entry["image"]["asset_id"] == f"img_{world.picture}"


# --- answers never leak --------------------------------------------------------------

def test_client_mode_sends_validation_without_option_flags(client, world):
    entry = item(fetch(client, world), world.items["exercise"])
    assert entry["validation"] == {"correct_option_id": "a"}
    assert entry["options"] == [
        {"id": "a", "text_target": "учусь", "text_explain": None, "image": None, "feedback_explain": None},
        {"id": "b", "text_target": "учишься", "text_explain": None, "image": None, "feedback_explain": None},
    ]


def test_an_option_in_the_explanation_language_follows_the_student(client, world):
    arabic = item(fetch(client, world), world.items["server"])
    assert arabic["options"][1] == {"id": "b", "text_target": None, "text_explain": "لا", "image": None, "feedback_explain": None}
    french = fetch(client, world, world.french)
    assert item(french, world.items["server"])["options"][1]["text_explain"] == "no"
    assert (world.items["server"], "option.b", "en") in missing(french)
    # A Russian option is never a gap: it is the language being learned.
    assert not [m for m in missing(french) if m[1] == "option.a"]


def test_server_mode_sends_no_answer_at_all(client, world):
    entry = item(fetch(client, world), world.items["server"])
    assert entry["validation"] is None
    assert "correct" not in json.dumps(entry["options"])
    # Explanations of wrong answers travel with the answer key only (Д-35).
    assert all(o["feedback_explain"] is None for o in entry["options"])
    assert entry["blank_feedback_explain"] == {}


def test_storage_keys_never_appear(client, world):
    response = client.get(v2_path(world.lesson), headers=token(world.arabic))
    assert "private/" not in response.text
    assert "storage_key" not in response.text
    assert "audio_key" not in response.text


def test_learner_state_is_not_part_of_this_response(client, world):
    text_body = client.get(v2_path(world.lesson), headers=token(world.arabic)).text
    for field in ("progress", "mastery", "review_card", "assignment", "attempt"):
        assert field not in text_body


# --- language policy -----------------------------------------------------------------

def test_a_missing_translation_falls_back_and_is_declared(client, world):
    body = fetch(client, world, world.french)
    assert body["title_explain"] == "At university"
    assert body["lang"]["explain_requested"] == "fr"
    assert body["lang"]["fallback_lang"] == "en"
    assert (None, "title_explain", "en") in missing(body)
    entry = item(body, world.items["vocabulary"])
    assert [e["form"] for e in entry["explanations"]] == ["teacher"]
    assert (world.items["vocabulary"], "explanations", "en") in missing(body)


def test_fallback_is_per_field(client, world):
    body = fetch(client, world)
    grammar = item(body, world.items["grammar"])
    assert grammar["explanation_explain"] == "Use **в**."
    assert (world.items["grammar"], "explanation_explain", "en") in missing(body)
    assert body["title_explain"] == "في الجامعة"


def test_a_field_without_either_language_is_null_and_declared(client, world):
    body = fetch(client, world, world.french)
    entry = item(body, world.items["sentence"])
    assert entry["explain"] is None
    assert entry["target"]["text"] == "Я учусь в университете."
    assert (world.items["sentence"], "explain", None) in missing(body)


def test_fallback_none_switches_the_fallback_off(client, world):
    body = fetch(client, world, world.french, fallback_lang="none")
    assert body["title_explain"] is None
    assert body["lang"]["fallback_lang"] is None
    assert (None, "title_explain", None) in missing(body)
    assert body["lang"]["explain_used"] is None


def test_the_cover_declares_its_gap_without_an_item(client, world):
    body = fetch(client, world)
    assert body["cover_image"]["alt_explain"] == "A lecture hall"
    assert (None, "cover_image.alt_explain", "en") in missing(body)


def test_a_query_language_overrides_the_account(client, world):
    body = fetch(client, world, explain_lang="en")
    assert body["title_explain"] == "At university"
    assert body["lang"]["explain_requested"] == "en"


def test_the_user_fallback_is_used_by_default(client, world, db):
    student = user(db, "fatima", "student", "fr", fallback="ar")
    body = fetch(client, world, student)
    assert body["title_explain"] == "في الجامعة"
    assert body["lang"]["fallback_lang"] == "ar"


# --- errors --------------------------------------------------------------------------

def error_of(response, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    assert response.json()["error"]["code"] == code


def test_no_token(client, world):
    error_of(client.get(v2_path(world.lesson)), 401, "unauthorized")


def test_an_unknown_lesson(client, world):
    error_of(client.get(v2_path(999_999_999), headers=token(world.arabic)), 404, "lesson_not_found")


@pytest.mark.parametrize("status,published", [("draft", None), ("review", None)])
def test_an_unpublished_lesson_looks_absent(client, world, db, status, published):
    db.execute(text("UPDATE lesson SET status = :s, published_at = NULL WHERE id = :l"),
               {"s": status, "l": world.lesson})
    error_of(client.get(v2_path(world.lesson), headers=token(world.arabic)), 404, "lesson_not_found")


def test_an_unsupported_language(client, world):
    response = client.get(v2_path(world.lesson), headers=token(world.arabic),
                          params={"explain_lang": "zh"})
    error_of(response, 400, "unsupported_language")
    assert "ar" in response.json()["error"]["details"]["supported"]


def test_an_unsupported_fallback(client, world):
    response = client.get(v2_path(world.lesson), headers=token(world.arabic),
                          params={"fallback_lang": "zh"})
    error_of(response, 400, "unsupported_language")


@pytest.mark.parametrize("value", ["abc", "0", "-1", "99999999999999999999"])
def test_an_invalid_id(client, world, value):
    response = client.get(f"/api/v2/content/lessons/{value}", headers=token(world.arabic))
    error_of(response, 422, "validation_error")


# --- caching -------------------------------------------------------------------------

def tag(world, explain: str = "ar") -> str:
    return f'"l{world.lesson}-r3-ru-{explain}"'


def test_the_etag_names_lesson_revision_and_languages(client, world):
    response = client.get(v2_path(world.lesson), headers=token(world.arabic))
    assert response.headers["etag"] == tag(world)
    assert response.headers["cache-control"] == "private, max-age=0, must-revalidate"


def test_a_matching_etag_returns_304_without_a_body(client, world):
    response = client.get(
        v2_path(world.lesson),
        headers={**token(world.arabic), "If-None-Match": tag(world)},
    )
    assert response.status_code == 304
    assert response.content == b""
    assert response.headers["etag"] == tag(world)


def test_another_language_is_another_representation(client, world):
    response = client.get(
        v2_path(world.lesson),
        headers={**token(world.arabic), "If-None-Match": tag(world, "en")},
    )
    assert response.status_code == 200


def test_a_new_revision_invalidates_the_tag(client, world, db):
    db.execute(text("UPDATE lesson SET revision = 4 WHERE id = :l"), {"l": world.lesson})
    response = client.get(
        v2_path(world.lesson),
        headers={**token(world.arabic), "If-None-Match": tag(world)},
    )
    assert response.status_code == 200


def test_an_etag_does_not_bypass_authentication(client, world):
    response = client.get(v2_path(world.lesson), headers={"If-None-Match": tag(world)})
    error_of(response, 401, "unauthorized")


# --- v1 and v2 (R2) ------------------------------------------------------------------

def test_an_old_client_rejects_v2(client, world):
    with pytest.raises(ValidationError) as exc:
        OldLesson.model_validate(fetch(client, world))
    assert "union_tag_invalid" in str(exc.value)


def test_an_old_client_rejects_locate_inside_a_known_type(client, world, db):
    db.execute(text("DELETE FROM lesson_item WHERE id = :i"), {"i": world.items["scene"]})
    with pytest.raises(ValidationError) as exc:
        OldLesson.model_validate(fetch(client, world))
    assert "literal_error" in str(exc.value)


@pytest.mark.parametrize("who", ["arabic", "french"])
def test_an_old_client_reads_v1(client, world, who):
    body = fetch(client, world, getattr(world, who), v1_path(world.lesson))
    lesson = OldLesson.model_validate(body)
    LessonResponseV1.model_validate(body)
    assert len(lesson.items) == 7


def test_v1_drops_scene_and_locate_only(client, world):
    body = fetch(client, world, path=v1_path(world.lesson))
    kept = {i["item_id"] for i in body["items"]}
    assert kept == set(world.items.values()) - {world.items["scene"], world.items["locate"]}


def test_v1_keeps_stored_positions(client, world):
    body = fetch(client, world, path=v1_path(world.lesson))
    assert [i["position"] for i in body["items"]] == [2, 3, 4, 5, 6, 7, 8]


def test_v1_declares_no_gap_for_a_dropped_item(client, world):
    body = fetch(client, world, world.french, v1_path(world.lesson))
    declared = {m["item_id"] for m in body["lang"]["missing_explanations"]}
    assert world.items["scene"] not in declared
    assert world.items["locate"] not in declared
    assert None not in declared


def test_the_same_item_is_identical_in_both_versions(client, world):
    old = fetch(client, world, path=v1_path(world.lesson))
    new = fetch(client, world)
    assert item(old, world.items["verb"]) == item(new, world.items["verb"])


def test_v1_shares_errors_and_caching(client, world):
    error_of(client.get(v1_path(world.lesson)), 401, "unauthorized")
    response = client.get(
        v1_path(world.lesson),
        headers={**token(world.arabic), "If-None-Match": tag(world)},
    )
    assert response.status_code == 304


# --- query budget (contract §7) ------------------------------------------------------

def count_queries(client, db, world) -> int:
    seen = []

    def record(conn, cursor, statement, *_):
        if statement.lstrip().upper().startswith("SELECT"):
            seen.append(statement)

    event.listen(db, "before_cursor_execute", record)
    try:
        fetch(client, world)
    finally:
        event.remove(db, "before_cursor_execute", record)
    return len(seen)


def test_the_query_count_does_not_grow_with_the_lesson(client, db, world):
    before = count_queries(client, db, world)

    next_position = 10
    for n in range(20):
        concept = one(db, "INSERT INTO concept (slug) VALUES (:s) RETURNING id", s=f"extra-{n}")
        extra = word(db, concept, "ru", f"слово{n}")
        word(db, concept, "ar", f"كلمة{n}")
        add_item(db, world.lesson, "vocabulary", next_position, "lexeme_id", extra)
        group = sentence_group(db, ru=f"Предложение {n}.", ar=f"جملة {n}.")
        add_item(db, world.lesson, "sentence", next_position + 1, "sentence_id", group["ru"])
        next_position += 2

    assert count_queries(client, db, world) == before


def test_the_query_budget_holds(client, db, world):
    # Contract §7 estimates about 8. A lesson using every kind, with pictures
    # added by 003, needs more; the limit is fixed so it cannot creep upward.
    assert count_queries(client, db, world) <= 14
