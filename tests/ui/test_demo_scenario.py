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
