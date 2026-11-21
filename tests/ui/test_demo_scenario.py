"""The demo scenario end to end in a real browser (ФТ-1, ФТ-5, ФТ-6, ПР-1).

Runs only against running servers, which it never starts itself:

    DEMO_URL=http://localhost:5173 pytest tests/ui -q

The API must allow teacher sign-up (ALLOW_TEACHER_SELF_SIGNUP=true) and use a
database meant for the demo, never the application database: the test
creates accounts. Every account gets a fresh e-mail, so runs do not collide.
DEMO_SHOTS=<folder> keeps a screenshot of each step for the demo script;
DEMO_CHROMIUM=<chrome.exe> uses a browser already installed.

Each person has a browser context of their own, as on two computers: the
session lives in sessionStorage, so contexts never share it.
"""

from __future__ import annotations

import os
import re
import uuid
from pathlib import Path

import pytest

BASE = os.environ.get("DEMO_URL")
SHOTS = Path(os.environ["DEMO_SHOTS"]) if os.environ.get("DEMO_SHOTS") else None
PASSWORD = "demo-pass-1"
ARABIC = re.compile("[؀-ۿ]")

pytestmark = pytest.mark.skipif(not BASE, reason="set DEMO_URL to run the browser scenario")

VIEWPORTS = {"desktop": {"width": 1280, "height": 800}, "phone": {"width": 390, "height": 844}}


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        # DEMO_CHROMIUM: a Chromium already on the machine, when the one
        # Playwright expects is not downloaded.
        b = p.chromium.launch(executable_path=os.environ.get("DEMO_CHROMIUM") or None)
        yield b
        b.close()


@pytest.fixture(params=list(VIEWPORTS))
def screen(request):
    return request.param


@pytest.fixture
def person(browser, screen):
    contexts = []

    def open_page():
        context = browser.new_context(viewport=VIEWPORTS[screen])
        contexts.append(context)
        return context.new_page()

    yield open_page
    for context in contexts:
        context.close()


def shot(page, screen: str, name: str) -> None:
    if SHOTS:
        SHOTS.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(SHOTS / f"{screen}-{name}.png"), full_page=True)


def no_sideways_scroll(page) -> None:
    width = page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
    assert width[0] <= width[1], f"page is {width[0]}px wide in a {width[1]}px window"


def register(page, *, name, email, role="student", page_lang="ar", explain="ar", native=None):
    page.goto(f"{BASE}/register")
    page.locator(".lang-switch select").select_option(page_lang)
    page.locator(f"input[name=role][value={role}]").check()
    page.locator("input[autocomplete=name]").fill(name)
    page.locator("input[type=email]").fill(email)
    page.locator("input[type=password]").fill(PASSWORD)
    if role == "student":
        if native:
            page.locator(".native-picker input").fill(native)
        page.locator("form select").last.select_option(explain)
    page.locator("form button.btn").click()


def finish_lesson(page, seen: list[str] | None = None) -> str:
    """Walks through every item, answering whatever is offered, and returns
    the score line. ``seen`` collects every text the student was shown."""
    for _ in range(80):
        # Finishing waits for the server, so wait for whichever comes first.
        page.wait_for_selector(".nav button.btn:not(.secondary), .center h1")
        if page.locator(".center h1").count():
            return page.locator(".center .big").inner_text()
        if seen is not None:
            seen.append(page.locator(".player").inner_text())
        exercise = page.locator(".exercise")
        if exercise.count() and exercise.locator("button.btn").count():
            if exercise.locator(".option").count():
                exercise.locator(".option").first.click()
            else:
                for blank in exercise.locator("input.blank").all():
                    blank.fill("а")
            exercise.locator("button.btn").click()
            page.wait_for_selector(".exercise strong")
            if seen is not None:
                seen.append(exercise.inner_text())
        current, total = page.locator(".nav .muted").inner_text().split(" / ")
        page.locator(".nav button.btn:not(.secondary)").click()
        if current == total:
            # The last button finishes the attempt on the server.
            page.wait_for_selector(".center h1")
    raise AssertionError("the lesson did not end")


def test_the_whole_demo(person, screen):
    run = uuid.uuid4().hex[:6]
    teacher, student, stranger = person(), person(), person()

    # 1. The teacher signs up, creates a group and an invite code.
    register(teacher, name="Ольга Петрова", email=f"olga-{run}@demo.test", role="teacher", page_lang="ru")
    teacher.wait_for_url("**/teacher")
    teacher.locator("input[placeholder='ИДБ-23-19']").fill(f"ИДБ-{run}")
    teacher.get_by_role("button", name="Создать").click()
    teacher.get_by_role("button", name="Пригласить студентов").click()
    code = teacher.locator(".code-box strong").inner_text()
    assert re.fullmatch(r"[A-Z2-9]{8}", code)
    shot(teacher, screen, "1-teacher-code")
    no_sideways_scroll(teacher)

    # 2. A student signs up in Arabic, choosing Bambara from the language list.
    register(student, name="Amal Hassan", email=f"amal-{run}@demo.test", native="bam")
    student.wait_for_url("**/learn")
    assert student.evaluate("document.documentElement.dir") == "rtl"
    student.locator("a.level-card[data-level=pre_a1]").click()   # home: the alphabet, then the levels; the units are on the level page
    student.locator("button.topic").first.click()
    student.wait_for_selector("a.small-btn")
    assert student.locator("a.small-btn").count() == 1, "only the first lesson is open"
    assert student.locator(".soon").count() >= 1, "the next lessons are locked"
    shot(student, screen, "2-student-map")
    no_sideways_scroll(student)

    # 3. The first lesson, answered on the server.
    student.locator("a.small-btn").first.click()
    student.wait_for_selector(".player")
    no_sideways_scroll(student)
    score = finish_lesson(student)
    assert re.match(r"\d+ / \d+", score)
    shot(student, screen, "3-lesson-done")

    # 4. The student joins the group with the code, typed in lower case.
    student.goto(f"{BASE}/progress")
    student.locator(".form.inline input").fill(code.lower())
    student.locator(".form.inline button").click()
    student.wait_for_selector("[role=status].ok-text")
    assert f"ИДБ-{run}" in student.locator(".my-groups").inner_text()
    shot(student, screen, "4-student-progress")
    no_sideways_scroll(student)

    # 5. The teacher sees the student, the language and the lesson.
    teacher.reload()
    teacher.wait_for_selector("table.table")
    report = teacher.locator("section.stack").inner_text()
    assert "Amal Hassan" in report
    assert "бамбара" in report.lower()
    shot(teacher, screen, "5-teacher-report")
    no_sideways_scroll(teacher)

    # 6. Separation: the student cannot open the teacher's page, and another
    #    teacher does not see this group at all.
    student.goto(f"{BASE}/teacher")
    student.wait_for_url(re.compile(r".*/learn$"))
    register(stranger, name="Иван Сидоров", email=f"ivan-{run}@demo.test", role="teacher", page_lang="ru")
    stranger.wait_for_url("**/teacher")
    stranger.wait_for_selector("aside")
    assert f"ИДБ-{run}" not in stranger.locator("aside").inner_text()
    stranger.goto(f"{BASE}/progress")
    stranger.wait_for_url(re.compile(r".*/teacher$"))

    # 7. The teacher removes the student; the student no longer sees the group.
    teacher.once("dialog", lambda dialog: dialog.accept())
    teacher.get_by_role("button", name="Исключить").first.click()
    teacher.wait_for_selector("text=В группе пока нет студентов")
    student.goto(f"{BASE}/progress")
    student.wait_for_selector(".form.inline")
    assert student.locator(".my-groups").count() == 0


def test_a_french_student_reads_french_choices(person, screen):
    run = uuid.uuid4().hex[:6]
    page = person()
    register(page, name="Moussa Keita", email=f"moussa-{run}@demo.test", page_lang="fr", explain="fr", native="bam")
    page.wait_for_url("**/learn")
    assert page.evaluate("document.documentElement.dir") == "ltr"
    page.locator("a.level-card[data-level=pre_a1]").click()   # home: the alphabet, then the levels; the units are on the level page
    page.locator("button.topic").first.click()
    page.locator("a.small-btn").first.click()
    page.wait_for_selector(".player")
    seen: list[str] = []
    finish_lesson(page, seen)
    text = "\n".join(seen)
    assert not ARABIC.search(text), ARABIC.search(text) and text[max(0, ARABIC.search(text).start() - 80):][:160]
    # The letter question used to offer و / ي / ا to every student.
    assert "Comment se lit cette lettre ?" in text
    assert "[u], comme « ou » dans « fou »" in text
    # Every answer reached the server: none was only checked in the browser.
    assert "Vérifié localement" not in text
    shot(page, screen, "6-french-lesson-done")


def test_homework_a_test_and_word_review(person, screen):
    run = uuid.uuid4().hex[:6]
    teacher, student = person(), person()
    register(teacher, name="Ольга Петрова", email=f"olga-hw-{run}@demo.test", role="teacher", page_lang="ru")
    teacher.wait_for_url("**/teacher")
    teacher.locator("input[placeholder='ИДБ-23-19']").fill(f"ДЗ-{run}")
    teacher.get_by_role("button", name="Создать").click()
    teacher.get_by_role("button", name="Пригласить студентов").click()
    code = teacher.locator(".code-box strong").inner_text()

    register(student, name="Amal Hassan", email=f"amal-hw-{run}@demo.test")
    student.wait_for_url("**/learn")
    student.goto(f"{BASE}/progress")
    student.locator(".form.inline input").fill(code)
    student.locator(".form.inline button").click()
    student.wait_for_selector("[role=status].ok-text")

    # 1. The teacher sets a test from the question bank and a lesson's words.
    teacher.reload()
    form = teacher.get_by_role("form", name="Новое задание")
    form.wait_for()
    form.locator("label", has_text="Вопросов").locator("input").fill("4")
    form.get_by_role("button", name="Задать").click()
    teacher.wait_for_selector("text=Задание отправлено студентам группы.")
    form.locator("label", has_text="Что задать").locator("select").select_option("list")
    form.get_by_role("button", name="Задать").click()
    teacher.wait_for_function("document.querySelectorAll('details.hw-detail').length === 2")
    shot(teacher, screen, "7-teacher-homework")
    no_sideways_scroll(teacher)

    # 2. The student sees both, takes the test; no verdict until it is handed in.
    student.goto(f"{BASE}/homework")
    student.wait_for_selector(".hw")
    assert student.locator(".hw").count() == 2
    shot(student, screen, "8-student-homework")
    no_sideways_scroll(student)
    student.get_by_role("link", name="ابدأ الاختبار").click()
    student.wait_for_selector(".exercise")
    for _ in range(4):
        exercise = student.locator(".exercise")
        if exercise.locator(".option").count():
            exercise.locator(".option").first.click()
        else:
            for blank in exercise.locator("input.blank").all():
                blank.fill("а")
        assert student.locator(".verdict").count() == 0
        if student.get_by_role("button", name="سلّم الاختبار").count():
            student.once("dialog", lambda dialog: dialog.accept())
            student.get_by_role("button", name="سلّم الاختبار").click()
            break
        counter = student.locator(".player .row .muted").first
        before = counter.inner_text()
        student.get_by_role("button", name="التالي").click()
        student.wait_for_function("(b) => document.querySelector('.player .row .muted').innerText !== b", arg=before)
    student.wait_for_selector(".result-list")
    assert re.search(r"\d+% · \d / 4", student.locator(".big").inner_text())
    shot(student, screen, "9-quiz-result")
    no_sideways_scroll(student)

    # 3. Word review: the word, the meaning on request, a grade; until none is due.
    student.goto(f"{BASE}/review")
    for _ in range(30):
        student.wait_for_selector(".flash .word, .stack > .card:not(.flash)")
        if not student.locator(".flash").count():
            break
        student.get_by_role("button", name="أظهر المعنى").click()
        meaning = student.locator(".flash .meaning").inner_text()
        assert ARABIC.search(meaning), meaning
        if screen == "phone":
            no_sideways_scroll(student)
        student.get_by_role("button", name="تذكّرت").click()
        student.get_by_role("button", name="تذكّرت").wait_for(state="detached")
    assert student.locator("text=انتهت مراجعة اليوم.").count() == 1
    shot(student, screen, "10-review-done")

    # 4. Both are done for the student and for the teacher.
    student.goto(f"{BASE}/homework")
    student.wait_for_selector(".hw")
    assert student.locator(".tag.completed").count() == 2
    teacher.reload()
    teacher.wait_for_function("document.querySelectorAll('details.hw-detail').length === 2")
    assert teacher.locator("details.hw-detail summary", has_text="1 / 1").count() == 2

    # 5. The teacher sees tries and the best score, then withdraws the word list.
    quiz = teacher.locator("details.hw-detail", has_text="Тест")
    quiz.locator("summary").click()
    assert quiz.locator("tbody td").nth(2).inner_text() == "1"          # one sitting
    words = teacher.locator("details.hw-detail", has_text="Слова")
    words.locator("summary").click()
    teacher.once("dialog", lambda dialog: dialog.accept())
    words.get_by_role("button", name="Удалить задание").click()
    teacher.wait_for_function("document.querySelectorAll('details.hw-detail').length === 1")
    shot(teacher, screen, "11-teacher-after-delete")
    no_sideways_scroll(teacher)
    student.goto(f"{BASE}/homework")
    student.wait_for_selector(".hw")
    assert student.locator(".hw").count() == 1


def test_the_unit_test_closes_the_unit(person, screen):
    run = uuid.uuid4().hex[:6]
    student = person()
    register(student, name="Amal Hassan", email=f"amal-unit-{run}@demo.test")
    student.wait_for_url("**/learn")
    for slug in ("bukvy_1", "bukvy_2", "bukvy_3", "bukvy_4", "bukvy_5", "bukvy_6", "bukvy_povtorenie"):
        student.goto(f"{BASE}/learn/level/pre_a1")
        student.locator("button.topic").first.click()
        student.locator(f"li[data-slug={slug}] a.small-btn").click()
        student.wait_for_selector(".player")
        finish_lesson(student)

    # The test station opens once every lesson of the unit is done.
    student.goto(f"{BASE}/learn/level/pre_a1")
    student.locator("button.topic").first.click()
    station = student.locator("li[data-slug=unit-test]")
    station.locator("a.small-btn").click()
    student.get_by_role("button", name="ابدأ الاختبار").click()
    student.wait_for_selector(".exercise")
    for _ in range(12):
        exercise = student.locator(".exercise")
        if exercise.locator(".option").count():
            exercise.locator(".option").first.click()
        else:
            for blank in exercise.locator("input.blank").all():
                blank.fill("а")
        if student.get_by_role("button", name="سلّم الاختبار").count():
            student.once("dialog", lambda dialog: dialog.accept())
            student.get_by_role("button", name="سلّم الاختبار").click()
            break
        before = student.locator(".player .row .muted").first.inner_text()
        student.get_by_role("button", name="التالي").click()
        student.wait_for_function("(b) => document.querySelector('.player .row .muted').innerText !== b", arg=before)
    verdict = student.locator(".center [role=status]")
    verdict.wait_for()
    text = verdict.inner_text()
    assert "نجحت" in text or "70%" in text
    if "نجحت" not in text:
        assert student.get_by_role("button", name="أعد الاختبار").count() == 1
    shot(student, screen, "12-unit-test-result")
    no_sideways_scroll(student)
