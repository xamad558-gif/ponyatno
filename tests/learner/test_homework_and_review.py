"""Homework (a lesson, a test from the bank, a word list) and spaced review — and who may see what."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from server.learner.services.review_card import NotRussian, ReviewCardService, Schedule, sm2
from test_attempts_api import (  # noqa: F401 — fixtures are shared by import
    client, db, engine, lesson_id, register, start,
)
from test_groups_and_progress import join, teacher_with_code

ARABIC = range(0x0600, 0x0700)


def group_with_student(client, email="amal@x.org"):
    t, gid, code = teacher_with_code(client)
    s = register(client, email)
    assert join(client, s, code).status_code == 200
    return t, gid, s


def assign(client, t, gid, **body):
    r = client.post(f"/api/v1/groups/{gid}/assignments", json=body, headers=t)
    assert r.status_code == 201, r.text
    return r.json()


def right_answer(db, question_id: int) -> dict:
    return db.execute(text("SELECT correct_snapshot FROM quiz_question WHERE id = :q"), {"q": question_id}).scalar_one()


def quiz_answer(client, h, attempt, question, answer, token=None):
    return client.post(f"/api/v1/me/quiz-attempts/{attempt}/answers", headers=h,
                       json={"client_token": token or str(uuid.uuid4()), "question_id": question, "answer": answer})


# --- a test from the question bank -------------------------------------------------------

def test_a_test_from_the_bank_is_taken_and_scored_on_the_server(client, db):
    t, gid, s = group_with_student(client)
    work = assign(client, t, gid, type="quiz", grammar_code="phon_letters", count=4, seed=11)
    assert work["question_count"] == 4 and work["total"] == 1 and work["done"] == 0
    assert work["title"].startswith("Тест")

    mine = client.get("/api/v1/me/assignments", headers=s).json()
    assert [(a["id"], a["type"], a["status"]) for a in mine] == [(work["id"], "quiz", "assigned")]

    paper = client.post(f"/api/v1/me/assignments/{work['id']}/quiz", headers=s).json()
    assert len(paper["questions"]) == 4
    assert "correct" not in str(paper) and "feedback" not in str(paper)   # the answers stay on the server
    first, second, *_ = paper["questions"]
    assert quiz_answer(client, s, paper["attempt_id"], first["id"], right_answer(db, first["id"])).status_code == 200
    wrong = {"id": "zzz"} if "id" in right_answer(db, second["id"]) else {"blanks": {"1": "щ"}}
    saved = quiz_answer(client, s, paper["attempt_id"], second["id"], wrong).json()
    assert saved["saved"] is True and "is_correct" not in saved    # no verdict before handing in

    result = client.post(f"/api/v1/me/quiz-attempts/{paper['attempt_id']}/finish", headers=s).json()
    assert (result["correct"], result["total"], result["score"]) == (1, 4, 25)   # unanswered count as wrong
    assert [r["is_correct"] for r in result["results"]] == [True, False, False, False]

    report = client.get(f"/api/v1/groups/{gid}/assignments", headers=t).json()[0]
    assert (report["done"], report["students"][0]["status"], report["students"][0]["score"]) == (1, "completed", 25)
    assert client.get("/api/v1/me/assignments", headers=s).json()[0]["status"] == "completed"


def test_a_question_is_answered_once_and_a_handed_in_test_takes_no_more(client, db):
    t, gid, s = group_with_student(client)
    work = assign(client, t, gid, type="quiz", grammar_code="phon_letters", count=2, seed=5)
    paper = client.post(f"/api/v1/me/assignments/{work['id']}/quiz", headers=s).json()
    q = paper["questions"][0]["id"]
    token = str(uuid.uuid4())
    first = quiz_answer(client, s, paper["attempt_id"], q, {"id": "a"}, token)
    assert quiz_answer(client, s, paper["attempt_id"], q, {"id": "a"}, token).json() == first.json()  # a retry
    changed = quiz_answer(client, s, paper["attempt_id"], q, {"id": "b"})
    assert (changed.status_code, changed.json()["error"]["code"]) == (409, "already_answered")
    client.post(f"/api/v1/me/quiz-attempts/{paper['attempt_id']}/finish", headers=s)
    late = quiz_answer(client, s, paper["attempt_id"], paper["questions"][1]["id"], {"id": "a"})
    assert late.status_code == 409
    again = client.post(f"/api/v1/me/assignments/{work['id']}/quiz", headers=s)
    assert (again.status_code, again.json()["error"]["code"]) == (409, "quiz_done")


def test_a_set_test_keeps_its_questions_after_the_lessons_change(client, db):
    t, gid, s = group_with_student(client)
    work = assign(client, t, gid, type="quiz", grammar_code="phon_letters", count=1, seed=3)
    paper = client.post(f"/api/v1/me/assignments/{work['id']}/quiz", headers=s).json()
    q = paper["questions"][0]["id"]
    expected = right_answer(db, q)
    db.execute(text("UPDATE exercise SET correct = '{\"id\": \"changed\"}' "
                    "WHERE id = (SELECT exercise_id FROM quiz_question WHERE id = :q)"), {"q": q})
    quiz_answer(client, s, paper["attempt_id"], q, expected)
    result = client.post(f"/api/v1/me/quiz-attempts/{paper['attempt_id']}/finish", headers=s).json()
    assert result["score"] == 100


def test_the_test_is_shown_in_the_student_language(client, db):
    t, gid, code = teacher_with_code(client)
    r = client.post("/api/v1/auth/register", json={
        "email": "moussa@x.org", "password": "pass-12345", "full_name": "Moussa",
        "native_lang": "bm", "explain_lang": "fr"})
    s = {"Authorization": f"Bearer {r.json()['access_token']}"}
    join(client, s, code)
    work = assign(client, t, gid, type="quiz", grammar_code="phon_letters", count=10, seed=1)
    paper = client.post(f"/api/v1/me/assignments/{work['id']}/quiz", headers=s).json()
    shown = str([(q["prompt_explain"], [o["text_explain"] for o in q["options"]]) for q in paper["questions"]])
    assert not any(ord(ch) in ARABIC for ch in shown)


def test_an_empty_topic_cannot_be_set_as_a_test(client, db):
    t, gid, _ = group_with_student(client)
    r = client.post(f"/api/v1/groups/{gid}/assignments", json={"type": "quiz", "grammar_code": "no_such"}, headers=t)
    assert r.status_code in (404, 422)


# --- a lesson as homework -------------------------------------------------------------------

def test_a_lesson_is_done_when_it_is_finished_after_it_was_set(client, db):
    t, gid, s = group_with_student(client)
    earlier = start(client, s, db)
    client.post(f"/api/v1/me/attempts/{earlier}/finish", headers=s)      # done before it was set
    work = assign(client, t, gid, type="lesson", lesson_id=lesson_id(db, "bukvy_1"))
    assert client.get("/api/v1/me/assignments", headers=s).json()[0]["status"] == "assigned"
    again = start(client, s, db)
    assert client.get("/api/v1/me/assignments", headers=s).json()[0]["status"] == "started"
    client.post(f"/api/v1/me/attempts/{again}/finish", headers=s)
    mine = client.get("/api/v1/me/assignments", headers=s).json()[0]
    assert (mine["id"], mine["status"], mine["score"]) == (work["id"], "completed", 100)


def test_a_lesson_set_as_homework_opens_ahead_of_the_course_order(client, db):
    t, gid, s = group_with_student(client)
    later = lesson_id(db, "bukvy_3")
    assert client.post("/api/v1/me/attempts", json={"lesson_id": later}, headers=s).status_code == 403
    assign(client, t, gid, type="lesson", lesson_id=later)
    assert client.post("/api/v1/me/attempts", json={"lesson_id": later}, headers=s).status_code == 201


def test_the_teacher_sees_each_student_tries_and_best_score(client, db):
    t, gid, s = group_with_student(client)
    work = assign(client, t, gid, type="lesson", lesson_id=lesson_id(db, "bukvy_1"))
    first = start(client, s, db)
    ex = db.execute(text("SELECT e.id FROM exercise e JOIN lesson l ON l.id = e.lesson_id WHERE l.slug = 'bukvy_1' "
                         "AND e.kind = 'mcq' AND e.answer_mode = 'client' ORDER BY e.id LIMIT 1")).scalar_one()
    client.post(f"/api/v1/me/attempts/{first}/answers", headers=s,
                json={"client_token": str(uuid.uuid4()), "exercise_id": ex, "answer": {"id": "b"}})   # wrong
    client.post(f"/api/v1/me/attempts/{first}/finish", headers=s)
    second = start(client, s, db)
    client.post(f"/api/v1/me/attempts/{second}/finish", headers=s)                                    # nothing wrong
    row = client.get(f"/api/v1/groups/{gid}/assignments", headers=t).json()[0]["students"][0]
    assert (row["attempts"], row["best_score"], row["status"]) == (2, 100, "completed")
    assert row["score"] == 100               # a redo can only raise the recorded score
    assert work["students"][0]["attempts"] == 0


def test_the_teacher_withdraws_homework_and_the_students_work_stays(client, db):
    t, gid, s = group_with_student(client)
    work = assign(client, t, gid, type="quiz", grammar_code="phon_letters", count=2, seed=4)
    paper = client.post(f"/api/v1/me/assignments/{work['id']}/quiz", headers=s).json()
    other = register(client, "ivan@x.org", role="teacher")
    assert client.delete(f"/api/v1/groups/{gid}/assignments/{work['id']}", headers=other).status_code == 404
    assert client.delete(f"/api/v1/groups/{gid}/assignments/{work['id']}", headers=s).status_code == 403
    assert client.delete(f"/api/v1/groups/{gid}/assignments/{work['id']}", headers=t).status_code == 204
    assert client.get(f"/api/v1/groups/{gid}/assignments", headers=t).json() == []
    assert client.get("/api/v1/me/assignments", headers=s).json() == []
    assert client.delete(f"/api/v1/groups/{gid}/assignments/{work['id']}", headers=t).status_code == 404
    kept = db.execute(text("SELECT count(*) FROM attempt WHERE id = :a"), {"a": paper["attempt_id"]}).scalar_one()
    assert kept == 1


# --- words and spaced review ------------------------------------------------------------------

def test_a_finished_lesson_puts_its_words_up_for_review(client, db):
    s = register(client, "amal@x.org")
    a = start(client, s, db)
    assert client.get("/api/v1/me/review", headers=s).json()["total"] == 0
    client.post(f"/api/v1/me/attempts/{a}/finish", headers=s)
    review = client.get("/api/v1/me/review", headers=s).json()
    assert review["total"] == review["due_count"] > 0
    word = review["cards"][0]["word"]
    assert word["form"] and word["meaning"] and any(ord(ch) in ARABIC for ch in word["meaning"])


def test_a_word_list_is_done_once_each_word_was_reviewed(client, db):
    t, gid, s = group_with_student(client)
    work = assign(client, t, gid, type="list", lesson_id=lesson_id(db, "bukvy_2"))
    assert work["word_count"] > 0
    cards = client.get("/api/v1/me/review", headers=s).json()["cards"]
    assert len(cards) == work["word_count"]
    for card in cards[:-1]:
        client.post(f"/api/v1/me/review/{card['id']}", json={"grade": "good"}, headers=s)
    assert client.get("/api/v1/me/assignments", headers=s).json()[0]["status"] == "started"
    client.post(f"/api/v1/me/review/{cards[-1]['id']}", json={"grade": "again"}, headers=s)
    assert client.get("/api/v1/me/assignments", headers=s).json()[0]["status"] == "completed"
    assert client.get(f"/api/v1/groups/{gid}/assignments", headers=t).json()[0]["done"] == 1


def test_a_remembered_word_waits_a_day_and_a_forgotten_one_comes_back_soon(client, db):
    t, gid, s = group_with_student(client)
    assign(client, t, gid, type="list", lesson_id=lesson_id(db, "bukvy_1"))
    first, second, *_ = client.get("/api/v1/me/review", headers=s).json()["cards"]
    now = datetime.now(UTC)
    good = client.post(f"/api/v1/me/review/{first['id']}", json={"grade": "good"}, headers=s).json()
    again = client.post(f"/api/v1/me/review/{second['id']}", json={"grade": "again"}, headers=s).json()
    assert good["interval_days"] == 1
    assert timedelta(hours=23) < datetime.fromisoformat(good["due_at"]) - now < timedelta(hours=25)
    assert datetime.fromisoformat(again["due_at"]) - now < timedelta(minutes=11)
    left = {c["id"] for c in client.get("/api/v1/me/review", headers=s).json()["cards"]}
    assert first["id"] not in left and second["id"] not in left    # neither is due right now
    assert client.post(f"/api/v1/me/review/{first['id']}", json={"grade": "meh"}, headers=s).status_code == 422


def test_sm2_spreads_remembered_words_out_and_resets_forgotten_ones():
    card = Schedule(2.5, 0, 0, 0)
    intervals = []
    for _ in range(4):
        card = sm2(card, 4)
        intervals.append(card.interval_days)
    assert intervals == [1, 6, 15, 38]
    lapsed = sm2(card, 1)
    assert (lapsed.interval_days, lapsed.repetitions, lapsed.lapses) == (0, 0, 1)
    assert lapsed.ease < card.ease
    floor = Schedule(1.3, 1, 1, 0)
    assert sm2(floor, 0).ease == 1.3
    assert sm2(Schedule(3.0, 6, 2, 0), 5).ease == 3.0


def test_g1_a_review_card_needs_a_russian_word(db):
    with Session(bind=db, join_transaction_mode="create_savepoint") as session:
        user = session.execute(text(
            "INSERT INTO user_account (email, password_hash, full_name, role, native_lang, ui_lang, explain_lang) "
            "VALUES ('g1@x.org', 'x', 'G', 'student', 'ar', 'ar', 'ar') RETURNING id")).scalar_one()
        arabic = session.execute(text("SELECT id FROM lexeme WHERE lang = 'ar' ORDER BY id LIMIT 1")).scalar_one()
        with pytest.raises(NotRussian):
            ReviewCardService(session).add_words(user, [arabic])


# --- who may see what -------------------------------------------------------------------

def test_only_the_group_teacher_sets_and_reads_homework(client, db):
    t, gid, s = group_with_student(client)
    other = register(client, "ivan@x.org", role="teacher")
    body = {"type": "lesson", "lesson_id": lesson_id(db, "bukvy_1")}
    assert client.post(f"/api/v1/groups/{gid}/assignments", json=body, headers=other).status_code == 404
    assert client.get(f"/api/v1/groups/{gid}/assignments", headers=other).status_code == 404
    assert client.post(f"/api/v1/groups/{gid}/assignments", json=body, headers=s).status_code == 403
    assert client.get("/api/v1/me/assignments", headers=t).status_code == 403


def test_a_student_sees_only_their_own_homework(client, db):
    t, gid, s = group_with_student(client)
    outsider = register(client, "nobody@x.org")
    work = assign(client, t, gid, type="quiz", grammar_code="phon_letters", count=2, seed=2)
    assert client.get("/api/v1/me/assignments", headers=outsider).json() == []
    assert client.post(f"/api/v1/me/assignments/{work['id']}/quiz", headers=outsider).status_code == 404
    paper = client.post(f"/api/v1/me/assignments/{work['id']}/quiz", headers=s).json()
    q = paper["questions"][0]["id"]
    assert quiz_answer(client, outsider, paper["attempt_id"], q, {"id": "a"}).status_code == 404
    assert client.post(f"/api/v1/me/quiz-attempts/{paper['attempt_id']}/finish", headers=outsider).status_code == 404


def test_homework_disappears_for_a_student_who_left_the_group(client, db):
    t, gid, s = group_with_student(client)
    assign(client, t, gid, type="lesson", lesson_id=lesson_id(db, "bukvy_1"))
    assert len(client.get("/api/v1/me/assignments", headers=s).json()) == 1
    client.delete(f"/api/v1/me/groups/{gid}", headers=s)
    assert client.get("/api/v1/me/assignments", headers=s).json() == []
    assert client.get(f"/api/v1/groups/{gid}/assignments", headers=t).json()[0]["total"] == 0


def test_homework_needs_someone_to_receive_it(client, db):
    t, gid, _ = teacher_with_code(client)
    r = client.post(f"/api/v1/groups/{gid}/assignments",
                    json={"type": "lesson", "lesson_id": lesson_id(db, "bukvy_1")}, headers=t)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "no_students")


# --- package 16: homework the teacher can act on ------------------------------------

def test_a_word_list_of_words_already_met_is_due_at_once(client, db):
    """Words learned in a lesson wait days for review; set as homework, they
    are due today, or the list could not be done before its due date."""
    t, gid, s = group_with_student(client)
    client.post(f"/api/v1/me/attempts/{start(client, s, db)}/finish", headers=s)
    for card in client.get("/api/v1/me/review", headers=s).json()["cards"]:
        client.post(f"/api/v1/me/review/{card['id']}", json={"grade": "good"}, headers=s)
    assert client.get("/api/v1/me/review", headers=s).json()["due_count"] == 0
    work = assign(client, t, gid, type="list", lesson_id=lesson_id(db, "bukvy_1"))
    cards = client.get("/api/v1/me/review", headers=s).json()["cards"]
    assert len(cards) == work["word_count"]
    for card in cards:
        assert client.post(f"/api/v1/me/review/{card['id']}", json={"grade": "good"}, headers=s).json()["interval_days"] > 1
    assert client.get("/api/v1/me/assignments", headers=s).json()[0]["status"] == "completed"


def test_homework_for_chosen_students_reaches_only_them(client, db):
    t, gid, code = teacher_with_code(client)
    amal, omar = register(client, "amal@x.org"), register(client, "omar@x.org")
    join(client, amal, code)
    join(client, omar, code)
    amal_id = client.get("/api/v1/auth/me", headers=amal).json()["id"]
    work = assign(client, t, gid, type="lesson", lesson_id=lesson_id(db, "bukvy_1"), student_ids=[amal_id])
    assert [x["name"] for x in work["students"]] == ["amal"]
    assert len(client.get("/api/v1/me/assignments", headers=amal).json()) == 1
    assert client.get("/api/v1/me/assignments", headers=omar).json() == []


# --- package 17: the teacher sees the words a student forgot -------------------------

def test_the_teacher_sees_which_words_a_student_forgot(client, db):
    t, gid, s = group_with_student(client)
    work = assign(client, t, gid, type="list", lesson_id=lesson_id(db, "bukvy_1"))
    assert client.get(f"/api/v1/groups/{gid}/assignments", headers=t).json()[0]["students"][0]["attempts"] == 0
    first, *rest = client.get("/api/v1/me/review", headers=s).json()["cards"]
    client.post(f"/api/v1/me/review/{first['id']}", json={"grade": "again"}, headers=s)
    for card in rest:
        client.post(f"/api/v1/me/review/{card['id']}", json={"grade": "good"}, headers=s)
    row = client.get(f"/api/v1/groups/{gid}/assignments", headers=t).json()[0]["students"][0]
    assert row["attempts"] == work["word_count"]
    assert row["forgotten"] == [first["word"]["stressed"]]
    # Recalled the next time: no longer listed as forgotten.
    client.post(f"/api/v1/me/review/{first['id']}", json={"grade": "good"}, headers=s)
    assert client.get(f"/api/v1/groups/{gid}/assignments", headers=t).json()[0]["students"][0]["forgotten"] == []
