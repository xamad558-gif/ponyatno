"""The two subsystems working on one database, end to end.


The path: a lesson with every item type -> review and publication -> group,
invite, assignment -> attempts and answers including ``locate`` -> error
analysis for the group -> review cards -> a quiz with snapshots -> translation
by the student's language -> deletions.

Each test runs inside a transaction that is rolled back. ``xfail`` marks an
open gap, not a success. F1, F3 and G2 were closed by migrations 004 and 005, G1 in the service.
"""

from __future__ import annotations

import json
import os
import subprocess
import uuid
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from _safety import safe_test_dsn
from server.content.services.lesson_item import grade

DSN = safe_test_dsn()

ITEM_TYPES = [
    "vocabulary", "verb", "sentence", "grammar",
    "dialogue", "exercise", "scene",
]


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


def one(conn, sql: str, **params):
    return conn.execute(text(sql), params).scalar_one()


def user(conn, slug: str, role: str, native: str, explain: str) -> int:
    return one(
        conn,
        "INSERT INTO user_account (email, password_hash, full_name, role, "
        "native_lang, ui_lang, explain_lang) "
        "VALUES (:e, 'x', :n, :r, :nl, :ui, :ex) RETURNING id",
        e=f"{slug}@x.org", n=slug, r=role, nl=native, ui=explain, ex=explain,
    )


def lexeme(conn, concept: int, lang: str, form: str, pos: str = "noun", position: int = 1) -> int:
    return one(
        conn,
        "INSERT INTO lexeme (concept_id, lang, form, pos, position) "
        "VALUES (:c, :l, :f, :p, :o) RETURNING id",
        c=concept, l=lang, f=form, p=pos, o=position,
    )


def sentence(conn, group: int, lang: str, body: str) -> int:
    return one(
        conn,
        "INSERT INTO sentence (group_id, lang, text, status) VALUES (:g, :l, :t, 'published') RETURNING id",
        g=group, l=lang, t=body,
    )


def exercise(conn, kind: str, correct: dict, *, grammar=None, image=None, lesson=None) -> int:
    return one(
        conn,
        "INSERT INTO exercise (kind, answer_mode, level_code, lesson_id, grammar_code, "
        "image_id, payload, correct, source, status) VALUES (:k, 'client', 'a1', :l, :g, "
        ":i, '{}', CAST(:c AS jsonb), 'authored', 'published') RETURNING id",
        k=kind, l=lesson, g=grammar, i=image, c=json.dumps(correct),
    )


def attempt(conn, student: int, lesson: int, revision: int = 1) -> int:
    return one(
        conn,
        "INSERT INTO attempt (user_id, kind, lesson_id, lesson_revision, started_at) "
        "VALUES (:u, 'practice', :l, :r, now()) RETURNING id",
        u=student, l=lesson, r=revision,
    )


def answer(conn, attempt_id: int, exercise_id, *, correct: bool, grammar=None,
           token=None, payload=None) -> None:
    conn.execute(
        text(
            "INSERT INTO attempt_answer (attempt_id, client_token, exercise_id, "
            "grammar_code, is_correct, answer, question_snapshot, answered_at) "
            "VALUES (:a, :t, :e, :g, :c, CAST(:p AS jsonb), '{\"text\": \"как показано\"}', now())"
        ),
        dict(a=attempt_id, t=token or uuid.uuid4(), e=exercise_id, g=grammar, c=correct,
             p=json.dumps(payload if payload is not None else {})),
    )


@pytest.fixture
def world(db):
    """A lesson holding every item type, and the people around it."""
    editor = user(db, "editor", "editor", "ru", "ru")
    reviewer = user(db, "reviewer", "editor", "ru", "ru")
    teacher = user(db, "teacher", "teacher", "ru", "ru")
    amina = user(db, "amina", "student", "ar", "ar")
    jean = user(db, "jean", "student", "fr", "fr")

    db.execute(text("INSERT INTO level (code, title, position) VALUES ('a1', '{\"ru\": \"A1\"}', 1)"))
    topic = one(
        db,
        "INSERT INTO topic (level_code, slug, title, position, status) "
        "VALUES ('a1', 'university', '{\"ru\": \"Университет\"}', 1, 'published') RETURNING id",
    )
    lesson = one(
        db,
        "INSERT INTO lesson (topic_id, slug, title, position, status, author_id) "
        "VALUES (:t, 'in-university', '{\"ru\": \"В университете\"}', 1, 'draft', :a) RETURNING id",
        t=topic, a=editor,
    )
    db.execute(text(
        "INSERT INTO grammar_rule (code, level_code, title, position, status) VALUES "
        "('prep_case', 'a1', '{\"ru\": \"Предложный падеж\"}', 1, 'published'), "
        "('verb_present', 'a1', '{\"ru\": \"Настоящее время\"}', 2, 'published')"
    ))
    rule = one(db, "SELECT id FROM grammar_rule WHERE code = 'prep_case'")

    concept = one(db, "INSERT INTO concept (slug) VALUES ('teacher') RETURNING id")
    noun = lexeme(db, concept, "ru", "преподаватель")
    lexeme(db, concept, "ar", "مدرّس")
    lexeme(db, concept, "ar", "أستاذ", position=2)
    lexeme(db, concept, "en", "teacher")

    verb_concept = one(db, "INSERT INTO concept (slug) VALUES ('to-study') RETURNING id")
    verb = lexeme(db, verb_concept, "ru", "учиться", "verb")
    db.execute(text("INSERT INTO verb_profile (lexeme_id, aspect) VALUES (:l, 'нсв')"), {"l": verb})
    verb_form = one(
        db,
        "INSERT INTO verb_form (verb_lexeme_id, tense, person, number, form) "
        "VALUES (:l, 'present', 1, 'sg', 'учусь') RETURNING id",
        l=verb,
    )

    group = one(db, "SELECT nextval('sentence_group_seq')")
    ru_sentence = sentence(db, group, "ru", "Я учусь в университете.")
    sentence(db, group, "ar", "أدرس في الجامعة.")

    dialogue = one(
        db,
        "INSERT INTO dialogue (topic_id, slug, title, level_code, status) "
        "VALUES (:t, 'dean', '{\"ru\": \"В деканате\"}', 'a1', 'published') RETURNING id",
        t=topic,
    )
    db.execute(
        text("INSERT INTO dialogue_line (dialogue_id, sentence_id, speaker, position) "
             "VALUES (:d, :s, 'Анна', 1)"),
        {"d": dialogue, "s": ru_sentence},
    )

    picture = one(
        db,
        "INSERT INTO media_asset (storage_key, mime, width, height, alt, source, license, status) "
        "VALUES ('img/hall.webp', 'image/webp', 1600, 900, "
        "'{\"en\": \"A lecture hall\"}', 'photo', 'own photo', 'published') RETURNING id",
    )
    db.execute(
        text("INSERT INTO image_spot (asset_id, position, x, y, concept_id) "
             "VALUES (:a, 1, 25, 40, :c), (:a, 2, 60, 55, :v)"),
        {"a": picture, "c": concept, "v": verb_concept},
    )

    prep = exercise(db, "mcq", {"id": "b"}, grammar="prep_case", lesson=lesson)
    locate = exercise(db, "locate", {"spot": 2}, image=picture, lesson=lesson)

    refs = [
        ("vocabulary", "lexeme_id", noun),
        ("verb", "lexeme_id", verb),
        ("sentence", "sentence_id", ru_sentence),
        ("grammar", "grammar_rule_id", rule),
        ("dialogue", "dialogue_id", dialogue),
        ("exercise", "exercise_id", prep),
        ("scene", "media_asset_id", picture),
        ("exercise", "exercise_id", locate),
    ]
    for position, (item_type, column, ref) in enumerate(refs, 1):
        db.execute(
            text(f"INSERT INTO lesson_item (lesson_id, item_type, position, {column}) "
                 "VALUES (:l, :t, :p, :r)"),
            {"l": lesson, "t": item_type, "p": position, "r": ref},
        )

    return SimpleNamespace(
        editor=editor, reviewer=reviewer, teacher=teacher, amina=amina, jean=jean,
        topic=topic, lesson=lesson, rule=rule, concept=concept, noun=noun, verb=verb,
        verb_form=verb_form, prep=prep, locate=locate, picture=picture,
    )


def publish(db, w) -> None:
    db.execute(
        text("INSERT INTO content_review (lesson_id, reviewer_id, revision, decision) "
             "VALUES (:l, :r, 1, 'approved')"),
        {"l": w.lesson, "r": w.reviewer},
    )
    db.execute(
        text("UPDATE lesson SET status = 'published', published_at = now() WHERE id = :l"),
        {"l": w.lesson},
    )


def make_group(db, w) -> int:
    group = one(
        db,
        "INSERT INTO study_group (teacher_id, name) VALUES (:t, 'ИДБ-1') RETURNING id",
        t=w.teacher,
    )
    for student in (w.amina, w.jean):
        db.execute(
            text("INSERT INTO group_member (study_group_id, user_id, joined_at) "
                 "VALUES (:g, :u, now())"),
            {"g": group, "u": student},
        )
    return group


# --- content ---------------------------------------------------------------------

def test_a_lesson_holds_every_item_type_in_order(db, world):
    rows = db.execute(
        text("SELECT item_type, position FROM lesson_item WHERE lesson_id = :l ORDER BY position"),
        {"l": world.lesson},
    ).all()
    assert {r.item_type for r in rows} == set(ITEM_TYPES)
    assert [r.position for r in rows] == list(range(1, 9))


def test_publication_records_who_approved_which_revision(db, world):
    publish(db, world)
    row = db.execute(
        text("SELECT l.status, l.published_at, r.reviewer_id, r.revision "
             "FROM lesson l JOIN content_review r ON r.lesson_id = l.id WHERE l.id = :l"),
        {"l": world.lesson},
    ).one()
    assert row.status == "published" and row.published_at is not None
    assert (row.reviewer_id, row.revision) == (world.reviewer, 1)


def test_published_status_without_a_date_is_rejected(db, world):
    with pytest.raises(IntegrityError, match="published_at_matches_status"):
        with db.begin_nested():
            db.execute(text("UPDATE lesson SET status = 'published' WHERE id = :l"),
                       {"l": world.lesson})


# --- group, invite, assignment ------------------------------------------------------

def test_an_invite_is_consumed_atomically_and_stops_at_its_limit(db, world):
    group = make_group(db, world)
    db.execute(
        text("INSERT INTO group_invite (study_group_id, created_by, token_hash, max_uses) "
             "VALUES (:g, :t, 'hash', 1)"),
        {"g": group, "t": world.teacher},
    )
    consume = text(
        "UPDATE group_invite SET uses_count = uses_count + 1 WHERE token_hash = 'hash' "
        "AND is_active AND uses_count < max_uses "
        "AND (expires_at IS NULL OR expires_at > now()) RETURNING study_group_id"
    )
    assert db.execute(consume).all() == [(group,)]
    assert db.execute(consume).all() == []


def test_an_assignment_reaches_each_student_of_the_group(db, world):
    publish(db, world)
    group = make_group(db, world)
    assignment = one(
        db,
        "INSERT INTO assignment (study_group_id, teacher_id, assignment_type, lesson_id, title) "
        "VALUES (:g, :t, 'lesson', :l, 'Урок 1') RETURNING id",
        g=group, t=world.teacher, l=world.lesson,
    )
    db.execute(
        text("INSERT INTO assignment_user (assignment_id, user_id) "
             "SELECT :a, user_id FROM group_member WHERE study_group_id = :g"),
        {"a": assignment, "g": group},
    )
    assert one(db, "SELECT count(*) FROM assignment_user WHERE status = 'assigned'") == 2


# --- attempts and grading ----------------------------------------------------------

def test_a_locate_answer_is_graded_on_the_server_and_stored(db, world):
    publish(db, world)
    with Session(bind=db, join_transaction_mode="create_savepoint") as session:
        right = grade(session, exercise_id=world.locate, answer={"spot": 2})
        wrong = grade(session, exercise_id=world.locate, answer={"spot": 1})
    assert (right, wrong) == (True, False)

    run = attempt(db, world.amina, world.lesson)
    answer(db, run, world.locate, correct=right, payload={"spot": 2})
    assert one(db, "SELECT answer->>'spot' FROM attempt_answer WHERE attempt_id = :a", a=run) == "2"


def test_a_retried_request_does_not_double_an_answer(db, world):
    run = attempt(db, world.amina, world.lesson)
    token = uuid.uuid4()
    answer(db, run, world.prep, correct=False, token=token)
    with pytest.raises(IntegrityError, match="attempt_id"):
        with db.begin_nested():
            answer(db, run, world.prep, correct=False, token=token)
    assert one(db, "SELECT count(*) FROM attempt_answer WHERE attempt_id = :a", a=run) == 1


def test_practice_may_repeat_the_same_exercise(db, world):
    run = attempt(db, world.amina, world.lesson)
    answer(db, run, world.prep, correct=False)
    answer(db, run, world.prep, correct=True)
    assert one(db, "SELECT count(*) FROM attempt_answer WHERE attempt_id = :a", a=run) == 2


def test_an_attempt_remembers_which_revision_was_answered(db, world):
    run = attempt(db, world.amina, world.lesson, revision=1)
    db.execute(text("UPDATE lesson SET revision = 2 WHERE id = :l"), {"l": world.lesson})
    assert one(db, "SELECT lesson_revision FROM attempt WHERE id = :a", a=run) == 1


# --- error analysis ------------------------------------------------------------------

def test_group_errors_come_from_one_table_and_survive_exercise_deletion(db, world):
    group = make_group(db, world)
    for student in (world.amina, world.jean):
        run = attempt(db, student, world.lesson)
        answer(db, run, world.prep, correct=False, grammar="prep_case")
    run = attempt(db, world.amina, world.lesson)
    answer(db, run, world.prep, correct=True, grammar="prep_case")

    report = text(
        "SELECT aa.grammar_code, count(*) FROM attempt_answer aa "
        "JOIN attempt a ON a.id = aa.attempt_id "
        "JOIN group_member m ON m.user_id = a.user_id AND m.study_group_id = :g "
        "WHERE NOT aa.is_correct GROUP BY aa.grammar_code"
    )
    assert db.execute(report, {"g": group}).all() == [("prep_case", 2)]

    db.execute(text("DELETE FROM lesson_item WHERE exercise_id = :e"), {"e": world.prep})
    db.execute(text("DELETE FROM exercise WHERE id = :e"), {"e": world.prep})
    assert db.execute(report, {"g": group}).all() == [("prep_case", 2)]


# --- review cards --------------------------------------------------------------------

CARD = ("INSERT INTO review_card (user_id, card_type, lexeme_id, verb_form_id, due_at) "
        "VALUES (:u, :t, :l, :v, now() - interval '1 hour')")


def test_one_word_has_separate_cards_per_aspect_and_no_duplicates(db, world):
    db.execute(text(CARD), dict(u=world.amina, t="meaning", l=world.verb, v=None))
    db.execute(text(CARD), dict(u=world.amina, t="verb_conjugation", l=None, v=world.verb_form))
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.execute(text(CARD), dict(u=world.amina, t="meaning", l=world.verb, v=None))
    due = one(db, "SELECT count(*) FROM review_card WHERE user_id = :u AND due_at <= now()",
              u=world.amina)
    assert due == 2


# --- quiz ----------------------------------------------------------------------------

def make_quiz(db, w, group: int) -> tuple[int, int]:
    quiz = one(
        db,
        "INSERT INTO quiz (author_id, study_group_id, title, question_count, seed, content_version) "
        "VALUES (:t, :g, 'Тест 1', 1, 42, 'bank-1-test') RETURNING id",
        t=w.teacher, g=group,
    )
    question = one(
        db,
        "INSERT INTO quiz_question (quiz_id, position, kind, exercise_id, prompt_snapshot, "
        "correct_snapshot) VALUES (:q, 1, 'mcq', :e, '{\"text\": \"В или на?\"}', "
        "'{\"id\": \"b\"}') RETURNING id",
        q=quiz, e=w.prep,
    )
    return quiz, question


def test_a_quiz_keeps_what_it_said_after_the_exercise_changes(db, world):
    quiz, question = make_quiz(db, world, make_group(db, world))
    db.execute(text("UPDATE exercise SET correct = '{\"id\": \"a\"}' WHERE id = :e"),
               {"e": world.prep})
    snapshot = one(db, "SELECT correct_snapshot FROM quiz_question WHERE id = :q", q=question)
    assert snapshot == {"id": "b"}


def test_a_quiz_question_takes_one_answer_per_attempt(db, world):
    quiz, question = make_quiz(db, world, make_group(db, world))
    run = one(
        db,
        "INSERT INTO attempt (user_id, kind, quiz_id, started_at) "
        "VALUES (:u, 'quiz', :q, now()) RETURNING id",
        u=world.amina, q=quiz,
    )
    insert = text(
        "INSERT INTO attempt_answer (attempt_id, client_token, quiz_question_id, is_correct, "
        "answer, question_snapshot, answered_at) "
        "VALUES (:a, :t, :q, true, '{}', '{}', now())"
    )
    db.execute(insert, dict(a=run, t=uuid.uuid4(), q=question))
    with pytest.raises(IntegrityError, match="uq_attempt_answer_attempt_id_quiz_question_id"):
        with db.begin_nested():
            db.execute(insert, dict(a=run, t=uuid.uuid4(), q=question))


def test_history_outlives_a_deleted_quiz(db, world):
    quiz, question = make_quiz(db, world, make_group(db, world))
    run = one(
        db,
        "INSERT INTO attempt (user_id, kind, quiz_id, started_at) "
        "VALUES (:u, 'quiz', :q, now()) RETURNING id",
        u=world.amina, q=quiz,
    )
    answer(db, run, world.prep, correct=True)
    db.execute(text("DELETE FROM quiz WHERE id = :q"), {"q": quiz})
    assert one(db, "SELECT quiz_id FROM attempt WHERE id = :a", a=run) is None
    assert one(db, "SELECT question_snapshot->>'text' FROM attempt_answer WHERE attempt_id = :a",
               a=run) == "как показано"


# --- translation by the student's language --------------------------------------------

EXPLAIN = """
    SELECT l.lang, l.form FROM lexeme l, user_account u
    WHERE u.id = :u AND l.concept_id = :c
      AND l.lang = CASE WHEN EXISTS (
            SELECT 1 FROM lexeme x WHERE x.concept_id = :c AND x.lang = u.explain_lang)
          THEN u.explain_lang ELSE u.fallback_lang END
    ORDER BY l.position, l.id
"""


def test_a_student_sees_their_language_in_position_order(db, world):
    rows = db.execute(text(EXPLAIN), {"u": world.amina, "c": world.concept}).all()
    assert rows == [("ar", "مدرّس"), ("ar", "أستاذ")]


def test_a_missing_translation_falls_back_to_english(db, world):
    rows = db.execute(text(EXPLAIN), {"u": world.jean, "c": world.concept}).all()
    assert rows == [("en", "teacher")]


# --- deletions -------------------------------------------------------------------------

def test_an_assigned_lesson_cannot_be_deleted(db, world):
    publish(db, world)
    group = make_group(db, world)
    db.execute(
        text("INSERT INTO assignment (study_group_id, teacher_id, assignment_type, lesson_id, title) "
             "VALUES (:g, :t, 'lesson', :l, 'Урок 1')"),
        {"g": group, "t": world.teacher, "l": world.lesson},
    )
    with pytest.raises(IntegrityError, match="fk_assignment_lesson_id"):
        with db.begin_nested():
            db.execute(text("DELETE FROM lesson WHERE id = :l"), {"l": world.lesson})


def test_a_listed_word_cannot_be_deleted(db, world):
    words = one(
        db,
        "INSERT INTO learning_list (owner_user_id, title) VALUES (:u, 'Мои слова') RETURNING id",
        u=world.amina,
    )
    db.execute(text("INSERT INTO list_item (learning_list_id, lexeme_id) VALUES (:a, :b)"),
               {"a": words, "b": world.noun})
    with pytest.raises(IntegrityError, match="fk_list_item_lexeme_id"):
        with db.begin_nested():
            db.execute(text("DELETE FROM lesson_item WHERE lexeme_id = :l"), {"l": world.noun})
            db.execute(text("DELETE FROM lexeme WHERE id = :l"), {"l": world.noun})


def test_a_picture_in_use_cannot_be_deleted(db, world):
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.execute(text("DELETE FROM media_asset WHERE id = :p"), {"p": world.picture})


def test_a_student_with_history_cannot_be_deleted(db, world):
    attempt(db, world.amina, world.lesson)
    with pytest.raises(IntegrityError, match="fk_attempt_user_id"):
        with db.begin_nested():
            db.execute(text("DELETE FROM user_account WHERE id = :u"), {"u": world.amina})


# --- the boundary -----------------------------------------------------------------------

CONTENT = {
    "level", "topic", "lesson", "lesson_item", "concept", "lexeme", "sentence",
    "lexeme_sentence", "verb_profile", "verb_form", "grammar_rule", "dialogue",
    "dialogue_line", "exercise", "content_review", "media_asset", "image_spot",
}
LEARNER = {
    "study_group", "group_invite", "group_member", "learning_list", "list_item",
    "assignment", "assignment_user", "attempt", "attempt_answer", "lesson_progress",
    "review_card", "quiz", "quiz_question",
}
FOREIGN_KEYS = """
    SELECT c.conrelid::regclass::text AS source, c.confrelid::regclass::text AS target,
           a.attname AS column_name
    FROM pg_constraint c
    JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1]
    WHERE c.contype = 'f' AND c.connamespace = 'public'::regnamespace
"""


def foreign_keys(db):
    return db.execute(text(FOREIGN_KEYS)).all()


def test_content_never_points_at_learner_tables(db):
    crossing = [r for r in foreign_keys(db) if r.source in CONTENT and r.target in LEARNER]
    assert crossing == []


def test_content_points_at_user_account_only_for_author_and_reviewer(db):
    columns = {
        (r.source, r.column_name) for r in foreign_keys(db)
        if r.source in CONTENT and r.target == "user_account"
    }
    assert columns == {("lesson", "author_id"), ("content_review", "reviewer_id")}


def test_learner_tables_reach_content_through_sixteen_keys(db):
    crossing = [r for r in foreign_keys(db) if r.source in LEARNER and r.target in CONTENT]
    assert len(crossing) == 16


# --- gaps closed by migrations 004 and 005 ----------------------------------------------

def test_f1_lesson_progress_records_the_revision(db, world):
    db.execute(text("INSERT INTO lesson_progress (user_id, lesson_id, lesson_revision) VALUES (:u, :l, 1)"),
               {"u": world.amina, "l": world.lesson})
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.execute(text("INSERT INTO lesson_progress (user_id, lesson_id) VALUES (:u, :l)"),
                       {"u": world.jean, "l": world.lesson})


def test_f3_quiz_question_kind_is_checked(db, world):
    quiz, _ = make_quiz(db, world, make_group(db, world))
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.execute(
                text("INSERT INTO quiz_question (quiz_id, position, kind, prompt_snapshot, "
                     "correct_snapshot) VALUES (:q, 2, 'locat', '{}', '{}')"),
                {"q": quiz},
            )


def test_g1_a_review_card_needs_a_russian_word():
    # Closed: the service refuses a translation lexeme; the behaviour is
    # tested in tests/learner/test_homework_and_review.py.
    from server.learner.services.review_card import NotRussian, ReviewCardService  # noqa: F401


def _list(db, world) -> int:
    words = one(
        db,
        "INSERT INTO learning_list (owner_user_id, title) VALUES (:u, 'Мои слова') RETURNING id",
        u=world.amina,
    )
    db.execute(
        text("INSERT INTO list_item (learning_list_id, lexeme_id, position) "
             "VALUES (:w, :a, 1), (:w, :b, 2)"),
        {"w": words, "a": world.noun, "b": world.verb},
    )
    return words


def _order(db, words: int) -> list[int]:
    return db.execute(text("SELECT lexeme_id FROM list_item WHERE learning_list_id = :w ORDER BY position"),
                      {"w": words}).scalars().all()


def test_g2_two_words_swap_places_in_one_update(db, world):
    words = _list(db, world)
    db.execute(text("UPDATE list_item SET position = 3 - position WHERE learning_list_id = :w"), {"w": words})
    assert _order(db, words) == [world.verb, world.noun]


def test_g2_a_real_duplicate_position_is_still_rejected(db, world):
    words = _list(db, world)
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.execute(text("UPDATE list_item SET position = 1 WHERE learning_list_id = :w"), {"w": words})


# --- withdrawal instead of deletion (Д-52) and the service guards -------------------------

def test_a_withdrawn_lesson_keeps_its_publication_date(db, world):
    db.execute(text("UPDATE lesson SET status = 'published', published_at = now() WHERE id = :l"),
               {"l": world.lesson})
    db.execute(text("UPDATE lesson SET status = 'withdrawn', withdrawn_at = now() WHERE id = :l"),
               {"l": world.lesson})
    assert one(db, "SELECT published_at IS NOT NULL FROM lesson WHERE id = :l", l=world.lesson)


def test_withdrawal_has_a_date_and_a_lesson_must_have_been_published(db, world):
    for sql in ("UPDATE exercise SET status = 'withdrawn' WHERE id = :x",
                "UPDATE lexeme SET status = 'withdrawn' WHERE id = :x",
                "UPDATE lesson SET status = 'withdrawn', withdrawn_at = now(), published_at = NULL WHERE id = :x"):
        target = world.lesson if "lesson" in sql else world.prep if "exercise" in sql else world.noun
        with pytest.raises(IntegrityError):
            with db.begin_nested():
                db.execute(text(sql), {"x": target})

def test_reorder_list_sets_the_new_order_in_one_call(db, world):
    from server.learner.services.guards import reorder_list

    words = _list(db, world)
    reorder_list(db, learning_list_id=words, lexeme_ids=[world.verb, world.noun])
    assert _order(db, words) == [world.verb, world.noun]


def test_reorder_list_refuses_other_words(db, world):
    from server.learner.services.guards import ListMismatch, reorder_list

    words = _list(db, world)
    for wrong in ([world.noun], [world.noun, world.noun], [world.noun, world.verb_form]):
        with pytest.raises(ListMismatch):
            reorder_list(db, learning_list_id=words, lexeme_ids=wrong)


def test_withdrawing_a_word_suspends_its_cards_and_its_verb_form_cards(db, world):
    from server.learner.services.guards import suspend_cards

    db.execute(text(CARD), dict(u=world.amina, t="meaning", l=world.verb, v=None))
    db.execute(text(CARD), dict(u=world.amina, t="verb_conjugation", l=None, v=world.verb_form))
    db.execute(text(CARD), dict(u=world.amina, t="meaning", l=world.noun, v=None))
    assert suspend_cards(db, lexeme_id=world.verb) == 2
    first = one(db, "SELECT max(suspended_at) FROM review_card WHERE status = 'suspended'")
    assert suspend_cards(db, lexeme_id=world.verb) == 0
    assert one(db, "SELECT max(suspended_at) FROM review_card WHERE status = 'suspended'") == first
    assert one(db, "SELECT count(*) FROM review_card WHERE status = 'active'") == 1


def test_suspend_cards_needs_exactly_one_target(db, world):
    from server.learner.services.guards import suspend_cards

    with pytest.raises(ValueError):
        suspend_cards(db)
    with pytest.raises(ValueError):
        suspend_cards(db, lexeme_id=world.noun, grammar_rule_id=world.rule)
