"""The seeded lessons, read back through the real endpoint."""

from __future__ import annotations

import os
import subprocess
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from _safety import safe_test_dsn
from old_consumer import OldLesson
from server.content.api import v1, v2
from server.content.schemas import LessonResponse
from server.content.seed import plain, seed, stressed
from server.content.services.grading import check
from server.content.services.lesson_item import grade
from server.core.db import get_session
from server.core.errors import install_error_handlers
from server.core.settings import Settings, get_settings
from server.core.storage import get_media_urls

DSN = safe_test_dsn()
SECRET = "s" * 40
UNIVERSITY = "v-universitete"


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
def session(db):
    with Session(bind=db, join_transaction_mode="create_savepoint") as s:
        yield s


@pytest.fixture
def seeded(session):
    result = seed(session)
    session.flush()
    return result


@pytest.fixture
def client(db):
    app = FastAPI()
    install_error_handlers(app)
    app.include_router(v1)
    app.include_router(v2)

    def provide():
        with Session(bind=db, join_transaction_mode="create_savepoint") as s:
            yield s

    app.dependency_overrides[get_session] = provide
    app.dependency_overrides[get_media_urls] = FakeMedia
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, database_url=DSN, jwt_secret=SECRET
    )
    return TestClient(app, raise_server_exceptions=False)


def student(db, explain: str) -> dict:
    user = db.execute(
        text(
            "INSERT INTO user_account (email, password_hash, full_name, role, native_lang, "
            "ui_lang, explain_lang) VALUES (:e, 'x', 'S', 'student', 'ar', :x, :x) RETURNING id"
        ),
        {"e": f"{explain}@x.org", "x": explain},
    ).scalar_one()
    value = jwt.encode(
        {"sub": str(user), "exp": datetime.now(UTC) + timedelta(minutes=5)}, SECRET, "HS256"
    )
    return {"Authorization": f"Bearer {value}"}


def lesson(client, db, seeded, explain: str, version: str = "v2", slug: str = UNIVERSITY) -> dict:
    response = client.get(
        f"/api/{version}/content/lessons/{seeded.lessons[slug]}", headers=student(db, explain)
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_plain_and_stressed_forms_come_from_one_source():
    assert plain("уч[у́сь]") == "учусь"
    assert stressed("уч[у́сь]") == "учу́сь"
    assert stressed("жить") is None


def test_running_it_twice_changes_nothing(session, db):
    first = seed(session)
    session.flush()
    before = db.execute(text("SELECT count(*) FROM lexeme")).scalar_one()
    second = seed(session)
    assert (first.created, second.created) == (True, False)
    assert second.lessons == first.lessons
    assert db.execute(text("SELECT count(*) FROM lexeme")).scalar_one() == before


def test_the_author_cannot_log_in(seeded, db):
    value = db.execute(text(
        "SELECT password_hash FROM user_account WHERE email = 'content-seed@ponyatno.local'"
    )).scalar_one()
    assert value == "!"


def test_it_passes_the_contract(client, db, seeded):
    LessonResponse.model_validate(lesson(client, db, seeded, "ar"))


def test_it_follows_the_lesson_steps_in_order(client, db, seeded):
    types = [i["type"] for i in lesson(client, db, seeded, "ar")["items"]]
    assert types == (
        ["vocabulary"] * 8 + ["scene"] + ["exercise"] * 3    # 1 words, the campus with its numbers, a match
        + ["sentence"] * 5                                    # 2 sentences
        + ["verb", "exercise"] * 2 + ["exercise"] * 2        # 3 each verb, its table, then choices
        + ["grammar", "exercise"]                             # 4 the rule
        + ["dialogue"] + ["exercise"] * 3                     # 5 listening
        + ["sentence"] * 3                                    # 6 repeat after
        + ["exercise"] * 7                                    # 7 writing, then putting words in order
    )


def test_it_can_be_published_russian_and_english_are_complete(client, db, seeded):
    """Д-32: every item has Russian text and an English translation."""
    body = lesson(client, db, seeded, "en")
    assert body["lang"]["missing_explanations"] == []


def test_arabic_is_complete_too(client, db, seeded):
    assert lesson(client, db, seeded, "ar")["lang"]["missing_explanations"] == []


def test_french_is_complete_too(client, db, seeded):
    body = lesson(client, db, seeded, "fr")
    assert body["title_explain"] == "À l’université"
    assert body["lang"]["missing_explanations"] == []


def test_marked_text_reaches_the_client(client, db, seeded):
    items = lesson(client, db, seeded, "ar")["items"]
    sentence = next(i for i in items if i["type"] == "sentence")
    assert sentence["target"]["text"] == "Я учусь в университете."
    assert sentence["target"]["marked_text"] == "Я учу́сь в университе́т[е]."


def test_words_show_their_examples(client, db, seeded):
    items = lesson(client, db, seeded, "ar")["items"]
    word = next(i for i in items if i["lexeme"]["form"] == "университет")
    assert word["lexeme"]["stressed_form"] == "университе́т"
    assert word["examples"][0]["explain"]["text"] == "أدرس في الجامعة."


def test_a_verb_shows_six_present_forms(client, db, seeded):
    items = lesson(client, db, seeded, "ar")["items"]
    verb = next(i for i in items if i["type"] == "verb")
    assert [f["form"] for f in verb["forms"]] == [
        "учусь", "учишься", "учится", "учимся", "учитесь", "учатся",
    ]


def test_each_verb_is_followed_by_its_conjugation_table(client, db, seeded):
    items = lesson(client, db, seeded, "ar")["items"]
    tables = [i for i in items if i.get("exercise_type") == "conjugation"]
    assert [t["prompt_target"] for t in tables] == ["учи́ться", "жить"]
    for table in tables:
        before = items[items.index(table) - 1]
        assert before["type"] == "verb" and before["lexeme"]["stressed_form"] == table["prompt_target"]
        assert table["grammar_code"] == "verb_present"
        # one row per person, each with one gap after the stem
        assert [r["text"].split()[0] for r in table["rows"]] == ["я", "ты", "он", "мы", "вы", "они́"]
        assert sorted(table["validation"]["blanks"]) == [str(n) for n in range(1, 7)]
        assert set(table["blank_feedback_explain"]) == set(table["validation"]["blanks"])
    assert tables[1]["rows"][0]["text"] == "я жив{1}"


def test_a_conjugation_takes_the_ending_or_the_whole_form(db, seeded, session):
    exercise_id = session.execute(text(
        "SELECT id FROM exercise WHERE kind = 'conjugation' AND prompt_target = 'жить'"
    )).scalar_one()
    ending = {"blanks": {"1": "у", "2": "ешь", "3": "ёт", "4": "ём", "5": "ёте", "6": "ут"}}
    whole = {"blanks": {**ending["blanks"], "1": "живу́"}}
    assert grade(session, exercise_id=exercise_id, answer=ending)
    assert grade(session, exercise_id=exercise_id, answer=whole)
    wrong = check(session, exercise_id, {"blanks": {**ending["blanks"], "6": "ят"}})
    assert not wrong.is_correct and wrong.error_code == "wrong_form"
    assert "-ут" in wrong.feedback["en"]


def test_the_campus_scene_numbers_three_places(client, db, seeded):
    items = lesson(client, db, seeded, "fr")["items"]
    scene = next(i for i in items if i["type"] == "scene")
    assert scene["image"]["url"]
    assert [(s["position"], s["form"], s["explain"]) for s in scene["spots"]] == [
        (1, "библиотека", "bibliothèque"), (2, "университет", "université"), (3, "общежитие", "résidence universitaire"),
    ]
    assert all(0 < s["x"] < 100 and 0 < s["y"] < 100 for s in scene["spots"])


def test_a_locate_question_asks_for_a_number_on_the_campus(client, db, seeded, session):
    items = lesson(client, db, seeded, "ar")["items"]
    scene = next(i for i in items if i["type"] == "scene")
    questions = [i for i in items if i.get("exercise_type") == "locate"]
    assert [q["prompt_target"] for q in questions] == ["Где библиоте́ка?", "Где общежи́тие?"]
    for question in questions:
        assert question["image"]["url"] == scene["image"]["url"]
        assert [s["position"] for s in question["spots"]] == [1, 2, 3]
        right = question["validation"]["correct_spot"]
        assert grade(session, exercise_id=question["exercise_id"], answer={"spot": right})
        assert not grade(session, exercise_id=question["exercise_id"], answer={"spot": 2})


def test_a_match_joins_five_words_to_their_meanings(client, db, seeded, session):
    items = lesson(client, db, seeded, "fr")["items"]
    match = next(i for i in items if i.get("exercise_type") == "match")
    words = {o["id"]: o["text_target"] for o in match["options"] if o["text_target"]}
    meanings = {o["id"]: o["text_explain"] for o in match["options"] if not o["text_target"]}
    pairs = match["validation"]["pairs"]
    assert {words[w]: meanings[m] for w, m in pairs.items()}["декана́т"] == "décanat"
    assert len(pairs) == 5 and set(pairs.values()) == set(meanings)
    assert grade(session, exercise_id=match["exercise_id"], answer={"pairs": pairs})
    swapped = {**pairs, "w1": pairs["w2"], "w2": pairs["w1"]}
    assert not grade(session, exercise_id=match["exercise_id"], answer={"pairs": swapped})
    assert not grade(session, exercise_id=match["exercise_id"], answer={"pairs": {"w1": pairs["w1"]}})


def test_an_order_question_builds_a_sentence_from_its_words(client, db, seeded, session):
    items = lesson(client, db, seeded, "en")["items"]
    questions = [i for i in items if i.get("exercise_type") == "order"]
    built = [" ".join(next(o["text_target"] for o in q["options"] if o["id"] == i) for i in q["validation"]["order"])
             for q in questions]
    assert built == ["Я живу́ в общежи́тии.", "Ле́кция в аудито́рии сто пять."]
    first = questions[0]
    right = first["validation"]["order"]
    assert grade(session, exercise_id=first["exercise_id"], answer={"order": right})
    assert not grade(session, exercise_id=first["exercise_id"], answer={"order": right[::-1]})


def test_a_match_or_order_that_does_not_add_up_is_refused():
    from server.content.importers.rki_lesson import LessonFileError, RkiLessonImporter
    match = {"slug": "m", "kind": "match"}
    payload = {"options": [{"id": "w1", "text": "кот"}, {"id": "m1", "text_explain": {"en": "cat"}},
                           {"id": "m2", "text_explain": {"en": "dog"}}]}
    with pytest.raises(LessonFileError):
        RkiLessonImporter._check_tiles(match, payload, {"pairs": {"w1": "m1"}})
    order = {"slug": "o", "kind": "order"}
    tiles = {"options": [{"id": "1", "text": "Это"}, {"id": "2", "text": "кот."}]}
    RkiLessonImporter._check_tiles(order, tiles, {"order": ["1", "2"]})
    with pytest.raises(LessonFileError):
        RkiLessonImporter._check_tiles(order, tiles, {"order": ["1", "1"]})


def test_the_dialogue_has_seven_lines(client, db, seeded):
    items = lesson(client, db, seeded, "ar")["items"]
    dialogue = next(i for i in items if i["type"] == "dialogue")
    assert len(dialogue["lines"]) == 7
    assert dialogue["lines"][1]["speaker"] == "Секретарь"


def test_each_exercise_grades_its_own_answer(client, db, seeded, session):
    items = lesson(client, db, seeded, "ar")["items"]
    exercises = [i for i in items if i["type"] == "exercise"]
    for exercise in exercises:
        validation = exercise["validation"]
        if "correct_option_id" in validation:
            right = {"id": validation["correct_option_id"]}
        elif "correct_spot" in validation:
            right = {"spot": validation["correct_spot"]}
        else:
            right = validation
        assert grade(session, exercise_id=exercise["exercise_id"], answer=right)
        assert not grade(session, exercise_id=exercise["exercise_id"], answer={"id": "z"})


def test_an_old_client_reads_it_through_v1(client, db, seeded):
    OldLesson.model_validate(lesson(client, db, seeded, "ar", "v1"))


def test_every_word_and_the_dialogue_have_a_picture(client, db, seeded):
    items = lesson(client, db, seeded, "fr")["items"]
    words = [i for i in items if i["type"] == "vocabulary"]
    assert len(words) == 8 and all(w["image"] and w["image"]["alt_explain"] for w in words)
    dialogue = next(i for i in items if i["type"] == "dialogue")
    assert dialogue["lines"][0]["image"]["alt_explain"].startswith("Tom au décanat")


def test_every_word_and_sentence_has_a_recording(db, seeded):
    from server.content.media import media_path
    keys = db.execute(text(
        "SELECT x.audio_key FROM lexeme x JOIN concept k ON k.id = x.concept_id "
        "JOIN topic t ON t.id = k.topic_id WHERE t.slug = 'university' AND x.lang = 'ru' "
        "UNION ALL SELECT s.audio_key FROM sentence s WHERE s.lang = 'ru' AND s.level_code = 'a1'"
    )).scalars().all()
    assert len(keys) == 24 and all(k and k.startswith("audio/a1/") and media_path(k) for k in keys)


# --- the first lesson of the course -------------------------------------------

FIRST = "bukvy_1"


def first(client, db, seeded, explain: str = "ar", version: str = "v2") -> dict:
    return lesson(client, db, seeded, explain, version, slug=FIRST)


def test_the_course_starts_from_zero(seeded, db):
    level, topic, slug = db.execute(text(
        "SELECT l.code, t.slug, s.slug FROM level l "
        "JOIN topic t ON t.level_code = l.code JOIN lesson s ON s.topic_id = t.id "
        "ORDER BY l.position, t.position, s.position LIMIT 1"
    )).one()
    assert (level, topic, slug) == ("pre_a1", "bukvy_i_zvuki", FIRST)


def test_a1_comes_after_pre_a1(seeded, db):
    rows = dict(db.execute(text("SELECT code, position FROM level")).all())
    assert rows["pre_a1"] < rows["a1"]


def test_an_older_database_with_a1_first_is_reordered(session, db):
    db.execute(text(
        "INSERT INTO level (code, title, position) VALUES ('a1', '{\"ru\": \"A1\"}', 1)"
    ))
    seed(session)
    session.flush()
    rows = dict(db.execute(text("SELECT code, position FROM level")).all())
    assert (rows["pre_a1"], rows["a1"]) == (1, 2)


def test_the_first_lesson_passes_the_contract(client, db, seeded):
    LessonResponse.model_validate(first(client, db, seeded))


def test_the_first_lesson_is_complete_in_arabic_and_english(client, db, seeded):
    for explain in ("ar", "en"):
        assert first(client, db, seeded, explain)["lang"]["missing_explanations"] == []


def test_the_first_lesson_follows_its_steps(client, db, seeded):
    types = [i["type"] for i in first(client, db, seeded)["items"]]
    assert types == (
        ["vocabulary"] * 6 + ["exercise"]                      # 1 words, then a match
        + ["sentence"] * 5 + ["grammar"] + ["exercise"] * 3
        + ["dialogue"] + ["exercise"] * 3 + ["sentence"] * 3
        + ["exercise"] * 2                                     # 7 the letters, then кот in order
    )


def test_the_first_words_are_the_planned_ones(client, db, seeded):
    items = first(client, db, seeded)["items"]
    words = [i["lexeme"]["form"] for i in items if i["type"] == "vocabulary"]
    assert words == ["мама", "кот", "там", "тут", "кто", "так"]
    mama = next(i for i in items if i["type"] == "vocabulary")
    assert mama["lexeme"]["stressed_form"] == "ма́ма"


def test_the_lesson_test_never_reaches_the_lesson_endpoint(client, db, seeded):
    """Step 8 carries the answers, so it is kept for /me/quizzes."""
    stored = set(db.execute(
        text("SELECT id FROM exercise WHERE lesson_id = :l AND answer_mode = 'server'"),
        {"l": seeded.lessons[FIRST]},
    ).scalars())
    assert len(stored) == 6
    served = {i["exercise_id"] for i in first(client, db, seeded)["items"] if i["type"] == "exercise"}
    assert served and not served & stored


def test_every_first_lesson_exercise_grades_its_own_answer(db, seeded, session):
    rows = db.execute(
        text("SELECT id, correct FROM exercise WHERE lesson_id = :l"),
        {"l": seeded.lessons[FIRST]},
    ).all()
    assert len(rows) == 15
    for exercise_id, correct in rows:
        assert grade(session, exercise_id=exercise_id, answer=correct)
        assert not grade(session, exercise_id=exercise_id, answer={"id": "z"})


LETTER_LESSONS = ["bukvy_1", "bukvy_2", "bukvy_3", "bukvy_4", "bukvy_5", "bukvy_6"]


def test_every_pre_a1_lesson_has_a_match_and_an_order(client, db, seeded, session):
    """A match after the words; an order question that closes step 7."""
    from server.content.seed import PRE_A1

    headers = student(db, "ar")
    for slug in PRE_A1:
        r = client.get(f"/api/v2/content/lessons/{seeded.lessons[slug]}", headers=headers)
        assert r.status_code == 200, r.text
        items = r.json()["items"]
        kinds = [(n, i.get("exercise_type")) for n, i in enumerate(items) if i.get("exercise_type") in ("match", "order")]
        after_words = max(n for n, i in enumerate(items) if i["type"] == "vocabulary") + 1
        assert kinds == [(after_words, "match"), (len(items) - 1, "order")], slug   # step 8 is not served
        match = items[after_words]
        words = [o for o in match["options"] if o["text_target"]]
        meanings = [o for o in match["options"] if not o["text_target"]]
        assert len(words) == len(meanings) == 5, slug
        assert len({o["text_explain"] for o in meanings}) == 5, slug     # no two meanings read the same
        assert grade(session, exercise_id=match["exercise_id"], answer={"pairs": match["validation"]["pairs"]})
        order = items[-1]
        assert grade(session, exercise_id=order["exercise_id"], answer={"order": order["validation"]["order"]})


def test_each_letters_lesson_spells_one_of_its_words(client, db, seeded):
    headers = student(db, "ar")
    for slug in LETTER_LESSONS:
        r = client.get(f"/api/v2/content/lessons/{seeded.lessons[slug]}", headers=headers)
        items = r.json()["items"]
        match = next(i for i in items if i.get("exercise_type") == "match")
        new = {i["lexeme"]["stressed_form"] or i["lexeme"]["form"] for i in items if i["type"] == "vocabulary"}
        assert {o["text_target"] for o in match["options"] if o["text_target"]} <= new, slug
        spell = items[-1]
        tiles = {o["id"]: o["text_target"] for o in spell["options"]}
        assert all(len(t) == 1 for t in tiles.values()), slug
        word = "".join(tiles[i] for i in spell["validation"]["order"])
        assert word in {i["lexeme"]["form"] for i in items if i["type"] == "vocabulary"}, slug


def test_the_listening_question_points_at_its_sentence(db, seeded):
    sentence = db.execute(text(
        "SELECT s.text FROM exercise e JOIN sentence s ON s.id = (e.payload->>'sentence_id')::bigint "
        "WHERE e.lesson_id = :l AND e.kind = 'listen'"
    ), {"l": seeded.lessons[FIRST]}).scalar_one()
    assert sentence == "Кот там."


def test_the_dialogue_is_the_knock_at_the_door(client, db, seeded):
    dialogue = next(i for i in first(client, db, seeded)["items"] if i["type"] == "dialogue")
    assert [line["speaker"] for line in dialogue["lines"]] == ["Том", "Ма́ма", "Том", "Ма́ма"]


def test_an_old_client_reads_the_first_lesson(client, db, seeded):
    OldLesson.model_validate(first(client, db, seeded, version="v1"))


# --- the course map ---------------------------------------------------------------

def get_json(client, db, path: str, explain: str = "ar", headers: dict | None = None):
    r = client.get(path, headers=headers or student(db, explain))
    assert r.status_code == 200, r.text
    return r.json()


def test_the_levels_start_with_pre_a1_and_its_letters(client, db, seeded):
    body = get_json(client, db, "/api/v1/content/levels")
    assert [lv["code"] for lv in body["levels"]] == ["pre_a1", "a1"]
    first = body["levels"][0]["topics"][0]
    assert first["slug"] == "bukvy_i_zvuki"
    assert first["lessons_count"] == 7
    assert first["title_explain"] == "الحروف والأصوات"


def test_the_topic_map_lists_its_lessons_as_stations_in_order(client, db, seeded):
    topic_id = db.execute(text("SELECT id FROM topic WHERE slug = 'bukvy_i_zvuki'")).scalar_one()
    body = get_json(client, db, f"/api/v1/content/topics/{topic_id}", explain="en")
    assert [s["slug"] for s in body["lessons"]] == [
        "bukvy_1", "bukvy_2", "bukvy_3", "bukvy_4", "bukvy_5", "bukvy_6", "bukvy_povtorenie"]
    assert [s["position"] for s in body["lessons"]] == [1, 2, 3, 4, 5, 6, 7]
    assert body["lessons"][0]["objective_explain"].startswith("I can read")


def test_pre_a1_has_six_units_in_course_order(client, db, seeded):
    body = get_json(client, db, "/api/v1/content/levels")
    topics = body["levels"][0]["topics"]
    assert [t["slug"] for t in topics] == [
        "bukvy_i_zvuki", "kak_zvuchit_slovo", "zdravstvuyte", "moi_veshchi", "na_zanyatii", "ya_chitayu"]
    assert [t["lessons_count"] for t in topics] == [7, 5, 6, 5, 5, 5]
    unit3 = db.execute(text("SELECT id FROM topic WHERE slug = 'zdravstvuyte'")).scalar_one()
    stations = get_json(client, db, f"/api/v1/content/topics/{unit3}", explain="fr")["lessons"]
    assert [s["slug"] for s in stations] == [
        "privet", "kto_eto", "chto_eto", "otkuda", "vezhlivo", "znakomstvo_povtorenie"]
    assert all(s["objective_explain"] for s in stations)


def test_an_unpublished_lesson_is_not_a_station(client, db, seeded):
    db.execute(text("UPDATE lesson SET status = 'draft', published_at = NULL WHERE slug = 'bukvy_3'"))
    topic_id = db.execute(text("SELECT id FROM topic WHERE slug = 'bukvy_i_zvuki'")).scalar_one()
    headers = student(db, "ar")
    body = get_json(client, db, f"/api/v1/content/topics/{topic_id}", headers=headers)
    assert [s["slug"] for s in body["lessons"]] == [
        "bukvy_1", "bukvy_2", "bukvy_4", "bukvy_5", "bukvy_6", "bukvy_povtorenie"]
    levels = get_json(client, db, "/api/v1/content/levels", headers=headers)
    assert levels["levels"][0]["topics"][0]["lessons_count"] == 6


def test_the_map_needs_a_token_a_known_topic_and_a_known_language(client, db, seeded):
    assert client.get("/api/v1/content/levels").status_code == 401
    headers = student(db, "ar")
    assert client.get("/api/v1/content/topics/999999", headers=headers).status_code == 404
    assert client.get("/api/v1/content/levels?explain_lang=xx", headers=headers).status_code == 400


# --- grading typed and chosen answers -----------------------------------------------

from server.content.services.grading import check, normalize  # noqa: E402


def exercise_id(db, lesson: str, kind: str) -> int:
    return db.execute(text(
        "SELECT e.id FROM exercise e JOIN lesson l ON l.id = e.lesson_id "
        "WHERE l.slug = :l AND e.kind = :k AND e.answer_mode = 'client' ORDER BY e.id LIMIT 1"
    ), {"l": lesson, "k": kind}).scalar_one()


def test_normalize_forgives_case_stress_yo_and_latin_lookalikes():
    assert normalize("  Э́то ") == "это"
    assert normalize("Ёлка") == normalize("елка")
    assert normalize("Kakao") == normalize("какао")   # typed on a Latin layout


def test_a_wrong_choice_brings_its_own_explanation(db, seeded, session):
    ex = exercise_id(db, "bukvy_1", "mcq")
    right = check(session, ex, {"id": "a"})
    wrong = check(session, ex, {"id": "b"})
    assert (right.is_correct, wrong.is_correct) == (True, False)
    assert wrong.error_code == "wrong_letter"
    assert "ت" in wrong.feedback["ar"]
    assert wrong.grammar_code == "phon_letters"
    assert "correct" not in str(wrong.snapshot)


def test_typed_letters_accept_the_wrong_keyboard_layout(db, seeded, session):
    ex = exercise_id(db, "bukvy_1", "fill_blank")
    answer = {"blanks": {"1": "K", "2": "a", "3": "o", "4": "о", "5": "у"}}  # 1–3 typed in Latin
    assert check(session, ex, answer).is_correct


def test_a_wrong_blank_names_the_error_of_that_blank(db, seeded, session):
    ex = exercise_id(db, "bukvy_2", "fill_blank")
    answer = {"blanks": {"1": "о", "2": "а", "3": "и", "4": "и", "5": "О"}}  # и instead of ы
    verdict = check(session, ex, answer)
    assert not verdict.is_correct
    assert verdict.error_code == "wrong_letter"
    assert "Ы" in verdict.feedback["ar"]


def test_a_sentence_carries_its_stress_marks(client, db, seeded):
    items = first(client, db, seeded)["items"]
    sentence = next(i for i in items if i["type"] == "sentence")
    assert sentence["target"]["text"] == "Мама тут."
    assert sentence["target"]["stressed_text"] == "Ма́ма тут."


def test_unit_6_teaches_the_first_verb_with_its_six_forms(client, db, seeded):
    unit6 = db.execute(text("SELECT id FROM topic WHERE slug = 'ya_chitayu'")).scalar_one()
    stations = get_json(client, db, f"/api/v1/content/topics/{unit6}", explain="ar")["lessons"]
    assert [s["slug"] for s in stations] == [
        "ya_znayu", "on_chitaet", "my_vy_oni", "moy_den", "pre_a1_povtorenie"]
    forms = db.execute(text(
        "SELECT f.stressed_form FROM verb_form f JOIN lexeme x ON x.id = f.verb_lexeme_id "
        "WHERE x.lang = 'ru' AND x.form = 'знать' ORDER BY f.number DESC, f.person"
    )).scalars().all()
    assert forms == ["зна́ю", "зна́ешь", "зна́ет", "зна́ем", "зна́ете", "зна́ют"]


def test_every_new_unit_exercise_grades_its_own_answer(db, seeded, session):
    rows = db.execute(text(
        "SELECT e.id, e.correct FROM exercise e JOIN lesson s ON s.id = e.lesson_id "
        "JOIN topic t ON t.id = s.topic_id WHERE t.slug IN ('moi_veshchi', 'na_zanyatii', 'ya_chitayu')"
    )).all()
    assert len(rows) == 5 * 15 + 5 * 15 + 4 * 17 + 15    # each lesson: 13 or 15, plus a match and an order
    for exercise_id, correct in rows:
        assert grade(session, exercise_id=exercise_id, answer=correct)
        assert not grade(session, exercise_id=exercise_id, answer={"id": "z"})


# --- wrong-answer explanations in v2 (Д-35) ------------------------------------

def _exercises(body: dict) -> list[dict]:
    return [i for i in body["items"] if i["type"] == "exercise"]


def test_v2_explains_a_wrong_choice_in_the_students_language(client, db, seeded):
    arabic = _exercises(lesson(client, db, seeded, "ar", slug="kto_eto"))
    english = _exercises(lesson(client, db, seeded, "en", slug="kto_eto"))
    first = next(e for e in arabic if e["exercise_type"] == "mcq" and any(o["feedback_explain"] for o in e["options"]))
    wrong = next(o for o in first["options"] if o["feedback_explain"])
    assert wrong["id"] != first["validation"]["correct_option_id"]
    assert "Кто" in wrong["feedback_explain"] and any("؀" <= c <= "ۿ" for c in wrong["feedback_explain"])
    same = next(e for e in english if e["exercise_id"] == first["exercise_id"])
    text = next(o for o in same["options"] if o["id"] == wrong["id"])["feedback_explain"]
    assert text and not any("؀" <= c <= "ۿ" for c in text)
    right = next(o for o in first["options"] if o["id"] == first["validation"]["correct_option_id"])
    assert right["feedback_explain"] is None


def test_v2_explains_a_wrong_gap_in_a_fill_in(client, db, seeded):
    fill = next(e for e in _exercises(lesson(client, db, seeded, "fr", slug="kto_eto")) if e["exercise_type"] == "fill_blank")
    assert fill["blank_feedback_explain"]
    assert set(fill["blank_feedback_explain"]) <= set(fill["validation"]["blanks"])


def test_v1_never_carries_the_explanations(client, db, seeded):
    for exercise in _exercises(lesson(client, db, seeded, "ar", "v1", slug="kto_eto")):
        assert exercise["blank_feedback_explain"] == {}
        assert all(o["feedback_explain"] is None for o in exercise["options"])
    OldLesson.model_validate(lesson(client, db, seeded, "en", "v1", slug="kto_eto"))


def _missing_fields(body: dict) -> list[str]:
    return [m["field"] for m in body["lang"]["missing_explanations"]]


def _drop_french_feedback(db, lesson_id: int) -> None:
    """Every lesson is complete in French now: take one explanation away."""
    db.execute(text(
        "UPDATE exercise SET payload = jsonb_set(payload, '{options}', ("
        "  SELECT jsonb_agg(CASE WHEN o ? 'feedback' THEN jsonb_set(o, '{feedback}', (o->'feedback') - 'fr') ELSE o END)"
        "  FROM jsonb_array_elements(payload->'options') o))"
        " WHERE id = (SELECT min(id) FROM exercise WHERE lesson_id = :l AND kind = 'mcq')"
    ), {"l": lesson_id})


def test_v2_reports_a_missing_explanation_of_a_wrong_answer(client, db, seeded):
    _drop_french_feedback(db, seeded.lessons[UNIVERSITY])
    assert any(f.endswith(".feedback") for f in _missing_fields(lesson(client, db, seeded, "fr", slug=UNIVERSITY)))


def test_v1_does_not_report_gaps_in_explanations_it_never_carries(client, db, seeded):
    _drop_french_feedback(db, seeded.lessons[UNIVERSITY])
    assert not any(f.endswith(".feedback") for f in _missing_fields(lesson(client, db, seeded, "fr", "v1", slug=UNIVERSITY)))


# --- unit 1 pictures --------------------------------------------------------------------

def test_unit_1_words_and_dialogues_carry_their_pictures(client, db, seeded):
    body = first(client, db, seeded, "ar")
    words = {i["lexeme"]["form"]: i for i in body["items"] if i["type"] == "vocabulary"}
    picture = words["мама"]["image"]
    assert picture["url"] == f"https://media.test/{picture['asset_id']}" and picture["asset_id"].startswith("img_")
    assert picture["alt_explain"] and picture["width"] and picture["height"]
    assert words["там"]["image"] is None            # an abstract word has no picture on purpose
    dialogue = next(i for i in body["items"] if i["type"] == "dialogue")
    assert dialogue["lines"][0]["image"] and dialogue["lines"][0]["image"]["alt_explain"]
    assert all(line["image"] is None for line in dialogue["lines"][1:])


def test_every_unit_1_picture_is_published_with_its_origin_and_a_file(db, seeded):
    from server.content.media import media_path
    rows = db.execute(text("SELECT storage_key, status, source, license, alt FROM media_asset WHERE storage_key LIKE 'unit1/%'")).all()
    assert len(rows) == 45                           # 24 words, 7 dialogue scenes and 14 pictures for questions
    for key, status, source, license_, alt in rows:
        assert status == "published" and source == "ai_generated" and license_.strip()
        assert {"ar", "en", "fr"} <= set(alt) and media_path(key) is not None


# --- unit 2 pictures --------------------------------------------------------------------

def test_unit_2_words_and_dialogues_carry_their_pictures(client, db, seeded):
    body = lesson(client, db, seeded, "fr", slug="reduktsiya")
    words = {i["lexeme"]["form"]: i for i in body["items"] if i["type"] == "vocabulary"}
    assert words["молоко"]["image"] and words["молоко"]["image"]["alt_explain"]
    assert words["хорошо"]["image"] is None         # an abstract word has no picture on purpose
    assert words["Москва"]["image"] is None         # no picture yet
    dialogue = next(i for i in body["items"] if i["type"] == "dialogue")
    assert dialogue["lines"][0]["image"]["alt_explain"].startswith("Le fils")


def test_every_unit_2_picture_is_published_with_its_origin_and_a_file(db, seeded):
    from server.content.media import media_path
    rows = db.execute(text("SELECT storage_key, status, source, alt FROM media_asset WHERE storage_key LIKE 'unit2/%'")).all()
    assert len(rows) == 32                           # 15 words, 5 dialogue scenes, 10 for questions, 2 for words
    for key, status, source, alt in rows:
        assert status == "published" and source == "ai_generated"
        assert {"ar", "en", "fr"} <= set(alt) and media_path(key) is not None
# --- recordings for units 1 and 2 ----------------------------------------------------

def test_unit_1_words_and_sentences_carry_their_recordings(client, db, seeded):
    body = first(client, db, seeded, "ar")
    word = next(i for i in body["items"] if i["type"] == "vocabulary" and i["lexeme"]["form"] == "мама")
    assert word["lexeme"]["audio"]["asset_id"].startswith("aud_") and word["lexeme"]["audio"]["url"]
    sentence = next(i for i in body["items"] if i["type"] == "sentence")
    assert sentence["target"]["audio"]
    dialogue = next(i for i in body["items"] if i["type"] == "dialogue")
    assert all(line["target"]["audio"] for line in dialogue["lines"])


def test_every_recording_of_units_1_and_2_has_its_file(db, seeded):
    from server.content.media import media_path
    words = db.execute(text("SELECT audio_key FROM lexeme WHERE audio_key LIKE 'audio/pre_a1/%'")).scalars().all()
    sentences = db.execute(text("SELECT DISTINCT audio_key FROM sentence WHERE audio_key LIKE 'audio/pre_a1/%'")).scalars().all()
    assert len(words) == 64 and len(sentences) == 125
    assert all(media_path(key) is not None for key in [*words, *sentences])


# --- pictures on questions -------------------------------------------------------------

def _questions(body: dict) -> dict[str, dict]:
    return {i["prompt_explain"]: i for i in body["items"] if i["type"] == "exercise"}


def test_a_question_about_the_dialogue_shows_a_picture_that_hints_at_its_answer(client, db, seeded):
    body = first(client, db, seeded, "ar")
    scene = next(i for i in body["items"] if i["type"] == "dialogue")["lines"][0]["image"]
    questions = _questions(body)
    assert questions["مَن يسأل: «Кто там?»"]["image"]["asset_id"] == scene["asset_id"]   # Tom asking at the door
    cat = questions["أين القط؟"]["image"]                                                 # the cat is «тут»
    assert cat["asset_id"] != scene["asset_id"] and "عند قدميه" in cat["alt_explain"]
    assert questions["أي حرف يُقرأ مثل «م»؟"]["image"] is None    # a letter question has nothing to look at


def test_units_1_and_2_have_a_picture_on_every_question_about_their_dialogue(db, seeded):
    keys = db.execute(text(
        "SELECT m.storage_key FROM exercise e JOIN media_asset m ON m.id = e.image_id"
        " WHERE m.storage_key ~ '^unit[12]/'"
    )).scalars().all()
    assert len(keys) == 34
    assert sum(k.split("/")[1].startswith("q_") for k in keys) == 22      # made for one question each
    # a picture reused from a word or a dialogue stays one file, not a copy
    assert db.execute(text("SELECT count(*) FROM media_asset WHERE storage_key LIKE '%l1_mama%'")).scalar_one() == 1


def test_seeding_again_puts_a_lost_question_picture_back(session, db):
    seed(session)
    session.flush()
    before = db.execute(text("SELECT count(*) FROM media_asset")).scalar_one()
    db.execute(text("UPDATE exercise SET image_id = NULL WHERE image_id IS NOT NULL AND kind <> 'locate'"))
    seed(session)
    session.flush()
    assert db.execute(text("SELECT count(*) FROM exercise WHERE image_id IS NOT NULL AND kind <> 'locate'")).scalar_one() == 34
    assert db.execute(text("SELECT count(*) FROM media_asset")).scalar_one() == before


# --- fill-ins one word per line ---------------------------------------------------------

def _fill(body: dict) -> dict:
    return next(i for i in body["items"] if i["type"] == "exercise" and i["exercise_type"] == "fill_blank")


def test_a_fill_in_comes_one_word_per_line_with_a_picture_of_it(client, db, seeded):
    body = first(client, db, seeded, "ar")
    fill = _fill(body)
    assert [row["text"] for row in fill["rows"]] == ["{1}то там?", "Ма́м{2}", "К{3}т там?", "К{4}т", "т{5}т"]
    assert all(row["image"]["url"] and row["image"]["alt_explain"] for row in fill["rows"])
    words = {i["lexeme"]["form"]: i for i in body["items"] if i["type"] == "vocabulary"}
    assert fill["rows"][1]["image"]["asset_id"] == words["мама"]["image"]["asset_id"]   # the word's own picture
    # the rows hold the same gaps as the sentence, so grading is unchanged
    assert sorted(g for row in fill["rows"] for g in __import__("re").findall(r"\{(\d+)\}", row["text"]))         == sorted(fill["validation"]["blanks"])


def test_every_fill_in_of_units_1_and_2_is_split_into_lines(db, seeded):
    rows = db.execute(text(
        "SELECT jsonb_array_length(e.payload->'rows') FROM exercise e"
        " WHERE e.kind = 'fill_blank' AND e.payload ? 'rows'"
    )).scalars().all()
    assert len(rows) == 12 and sum(rows) == 65
    without = db.execute(text(
        "SELECT row->>'text' FROM exercise e, jsonb_array_elements(e.payload->'rows') row"
        " WHERE e.kind = 'fill_blank' AND row->>'image_id' IS NULL"
    )).scalars().all()
    assert without == ["сл{6}во"]                   # every line has a picture of its word, but «слово» is abstract


def test_v1_does_not_carry_the_lines(client, db, seeded):
    assert _fill(first(client, db, seeded, "ar", "v1"))["rows"] == []


def test_a_fill_in_whose_lines_lose_a_gap_is_refused():
    from server.content.importers.rki_lesson import LessonFileError, RkiLessonImporter
    entry = {"slug": "x", "payload": {"text": "{1}о{2}", "blanks": ["1", "2"], "rows": [{"text": "{1}о"}]}}
    with pytest.raises(LessonFileError):
        RkiLessonImporter._rows(object(), entry)


def test_seeding_again_gives_an_old_fill_in_its_lines(session, db):
    seed(session)
    session.flush()
    db.execute(text("UPDATE exercise SET payload = payload - 'rows' WHERE kind = 'fill_blank'"))
    seed(session)
    session.flush()
    assert db.execute(text("SELECT count(*) FROM exercise WHERE kind = 'fill_blank' AND payload ? 'rows'")).scalar_one() == 12


def test_seeding_again_adds_no_picture_twice(session, db):
    seed(session)
    session.flush()
    before = db.execute(text("SELECT count(*) FROM media_asset")).scalar_one()
    db.execute(text("UPDATE concept SET image_id = NULL WHERE slug = 'kot'"))
    seed(session)
    session.flush()
    assert db.execute(text("SELECT count(*) FROM media_asset")).scalar_one() == before
    assert db.execute(text("SELECT image_id FROM concept WHERE slug = 'kot'")).scalar_one() is not None


# --- a newer lesson file replaces the lesson -----------------------------------

def _first_file() -> dict:
    import json

    from server.content.seed import SEED_DATA
    return json.loads((SEED_DATA / f"{FIRST}.json").read_text(encoding="utf8"))


def _statuses(db, lesson_id: int) -> dict[int, str]:
    return dict(db.execute(text("SELECT id, status FROM exercise WHERE lesson_id = :l"), {"l": lesson_id}).all())


def _newer_first_file() -> dict:
    """bukvy_1 one revision on: the letter order is gone, one prompt reworded."""
    doc = _first_file()
    doc["lesson"]["revision"] = doc["lesson"].get("revision", 1) + 1
    doc["exercises"] = [e for e in doc["exercises"] if e["slug"] != "b1_order"]
    doc["items"] = [i for i in doc["items"] if i["ref"] != "b1_order"]
    for position, item in enumerate(doc["items"], 1):
        item["position"] = position
    match = next(e for e in doc["exercises"] if e["slug"] == "b1_match")
    match["prompt_explain"] = {**match["prompt_explain"], "ar": "صِل الكلمة بمعناها."}
    return doc


def test_a_newer_file_replaces_the_lesson_and_keeps_its_id(session, db, seeded):
    from server.content.importers.rki_lesson import import_lesson

    lesson_id = seeded.lessons[FIRST]
    before = _statuses(db, lesson_id)
    result = import_lesson(session, _newer_first_file(), author_id=1)
    session.flush()
    assert (result.lesson_id, result.created, result.replaced) == (lesson_id, False, True)
    after = _statuses(db, lesson_id)
    # Nothing is deleted: the reworded match is a new row, the old one and the
    # dropped order are withdrawn (Д-52), everything else keeps its row.
    assert set(before) < set(after) and len(after) == len(before) + 1
    gone = {i for i, status in after.items() if status == "withdrawn"}
    assert len(gone) == 2 and gone <= set(before)
    assert db.execute(text("SELECT bool_and(withdrawn_at IS NOT NULL) FROM exercise WHERE id = ANY(:ids)"),
                      {"ids": list(gone)}).scalar_one()
    kinds = dict(db.execute(text("SELECT id, kind FROM exercise WHERE id = ANY(:ids)"), {"ids": list(gone)}).all())
    assert sorted(kinds.values()) == ["match", "order"]
    served = db.execute(text(
        "SELECT exercise_id FROM lesson_item WHERE lesson_id = :l AND exercise_id IS NOT NULL"), {"l": lesson_id}).scalars().all()
    assert not set(served) & gone and len(served) == len(set(served))
    assert db.execute(text("SELECT revision FROM lesson WHERE id = :l"), {"l": lesson_id}).scalar_one() == \
        _newer_first_file()["lesson"]["revision"]


def test_the_newer_lesson_is_what_students_get(client, db, session, seeded):
    from server.content.importers.rki_lesson import import_lesson

    import_lesson(session, _newer_first_file(), author_id=1)
    session.flush()
    items = first(client, db, seeded)["items"]
    assert [i.get("exercise_type") for i in items].count("order") == 0
    match = next(i for i in items if i.get("exercise_type") == "match")
    assert match["prompt_explain"] == "صِل الكلمة بمعناها."


def test_an_answer_to_a_dropped_exercise_keeps_its_exercise(session, db, seeded):
    from server.content.importers.rki_lesson import import_lesson

    lesson_id = seeded.lessons[FIRST]
    order = db.execute(text("SELECT id FROM exercise WHERE lesson_id = :l AND kind = 'order'"), {"l": lesson_id}).scalar_one()
    import_lesson(session, _newer_first_file(), author_id=1)
    session.flush()
    assert db.execute(text("SELECT status FROM exercise WHERE id = :e"), {"e": order}).scalar_one() == "withdrawn"
    assert grade(session, exercise_id=order, answer={"order": ["1", "2", "3"]})


def test_an_exercise_that_comes_back_is_published_again_on_its_own_row(session, db, seeded):
    from server.content.importers.rki_lesson import import_lesson

    lesson_id = seeded.lessons[FIRST]
    order = db.execute(text("SELECT id FROM exercise WHERE lesson_id = :l AND kind = 'order'"), {"l": lesson_id}).scalar_one()
    import_lesson(session, _newer_first_file(), author_id=1)
    session.flush()
    again = _first_file()
    again["lesson"]["revision"] = _newer_first_file()["lesson"]["revision"] + 1
    import_lesson(session, again, author_id=1)
    session.flush()
    assert db.execute(text("SELECT status, withdrawn_at FROM exercise WHERE id = :e"), {"e": order}).one() ==         ("published", None)


def test_the_same_revision_changes_nothing(session, db, seeded):
    from server.content.importers.rki_lesson import import_lesson

    lesson_id = seeded.lessons[FIRST]
    doc = _newer_first_file()
    doc["lesson"]["revision"] = _first_file()["lesson"].get("revision", 1)
    items = db.execute(text("SELECT id FROM lesson_item WHERE lesson_id = :l ORDER BY id"), {"l": lesson_id}).scalars().all()
    result = import_lesson(session, doc, author_id=1)
    session.flush()
    assert not result.replaced
    assert db.execute(text("SELECT id FROM lesson_item WHERE lesson_id = :l ORDER BY id"), {"l": lesson_id}).scalars().all() == items
    assert "withdrawn" not in _statuses(db, lesson_id).values()


def test_a_lesson_an_editor_has_open_is_not_replaced(session, db, seeded):
    from server.content.importers.rki_lesson import import_lesson

    lesson_id = seeded.lessons[FIRST]
    db.execute(text("UPDATE lesson SET status = 'review', published_at = NULL WHERE id = :l"), {"l": lesson_id})
    result = import_lesson(session, _newer_first_file(), author_id=1)
    session.flush()
    assert not result.replaced
    assert "withdrawn" not in _statuses(db, lesson_id).values()
