"""The demonstration lessons: the course starts from zero.

    python -m server.content.seed

1. ``bukvy_1`` — Pre-A1, the first letters. The course begins here.
2. «В университете» — A1. It assumes reading, conjugation and the
   prepositional of place, so it comes after Pre-A1.

Running it twice changes nothing: an existing lesson is left alone. In the
university lesson Russian is written once with stress marks and ``[..]``
around the changing part; the plain forms are derived here, so they cannot
disagree with the CHECKs (Д-34, Д-42).

The account it creates cannot log in: its password hash matches no password.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

import server.models  # noqa: F401 — registers every table

from ..core.models import UserAccount
from .models.curriculum import Lesson, Level, Topic
from .models.lexical import (
    Concept,
    Lexeme,
    LexemeSentence,
    Sentence,
    VerbForm,
    VerbProfile,
    sentence_group_seq,
)
from .importers.rki_lesson import import_lesson
from .models.material import Dialogue, DialogueLine, Exercise, GrammarRule
from .services.lesson_item import LessonItemService

SEED_DATA = Path(__file__).parent / "seed_data"
DATA = SEED_DATA / "university_lesson.json"
# Pre-A1, units 1–6 in course order. A unit is a topic; its lessons keep
# their position inside it.
PRE_A1 = [
    "bukvy_1", "bukvy_2", "bukvy_3", "bukvy_4", "bukvy_5", "bukvy_6", "bukvy_povtorenie",
    "udarenie", "reduktsiya", "oglushenie", "intonatsiya", "zvuki_povtorenie",
    "privet", "kto_eto", "chto_eto", "otkuda", "vezhlivo", "znakomstvo_povtorenie",
    "on_ona_ono", "moy_moya", "semya", "mnozhestvennoe", "veshchi_povtorenie",
    "komandy", "chisla_1", "chisla_2", "kakoy_den", "zanyatie_povtorenie",
    "ya_znayu", "on_chitaet", "my_vy_oni", "moy_den", "pre_a1_povtorenie",
]
FIRST_LESSONS = [SEED_DATA / f"{slug}.json" for slug in PRE_A1]
# The order of the course. Pre-A1 comes first: a student who cannot read yet
# starts there, not in the middle of A1.
LEVELS = [
    ("pre_a1", 1, {"ru": "Pre-A1", "ar": "ما قبل A1", "en": "Pre-A1", "fr": "Pré-A1"}),
    ("a1", 2, {"ru": "A1", "ar": "المستوى A1", "en": "Level A1", "fr": "Niveau A1"}),
]
STRESS = "́"
AUTHOR_EMAIL = "content-seed@ponyatno.local"
PERSONS = [(1, "sg"), (2, "sg"), (3, "sg"), (1, "pl"), (2, "pl"), (3, "pl")]


@dataclass
class SeedResult:
    lessons: dict[str, int]
    created: bool

    @property
    def first_lesson_id(self) -> int:
        return next(iter(self.lessons.values()))


def plain(text: str) -> str:
    return text.replace(STRESS, "").replace("[", "").replace("]", "")


def stressed(text: str) -> str | None:
    """The stressed form, or nothing if the text carries no mark."""
    clean = text.replace("[", "").replace("]", "")
    return clean if STRESS in clean else None


class Seeder:
    def __init__(self, session: Session, data: dict) -> None:
        self.session = session
        self.data = data
        self.position = 0
        self.items = LessonItemService(session)

    def _one(self, model, **filters):
        return self.session.scalars(select(model).filter_by(**filters)).first()

    def _add(self, row):
        self.session.add(row)
        self.session.flush()
        return row

    def _author(self) -> UserAccount:
        return author(self.session)

    def _concept(self, slug: str, word: dict, pos: str) -> Lexeme:
        concept = self._add(
            Concept(slug=slug, topic_id=self.topic.id, level_code=self.level.code)
        )
        russian = self._add(
            Lexeme(
                concept_id=concept.id,
                lang="ru",
                form=plain(word["ru"]),
                stressed_form=stressed(word["ru"]),
                pos=pos,
                gender=word.get("gender"),
            )
        )
        for lang in ("ar", "en"):
            for position, meaning in enumerate(word[lang], 1):
                self._add(
                    Lexeme(
                        concept_id=concept.id, lang=lang, form=meaning,
                        pos=pos, position=position,
                    )
                )
        return russian

    def _sentence(self, entry: dict) -> Sentence:
        """One sentence and its translations; the same text is reused."""
        text = plain(entry["ru"])
        existing = self._one(Sentence, lang="ru", text=text)
        if existing:
            return existing
        group = self.session.execute(sentence_group_seq.next_value()).scalar_one()
        russian = self._add(
            Sentence(
                group_id=group,
                lang="ru",
                text=text,
                stressed_text=stressed(entry["ru"]),
                marked_text=entry["ru"] if "[" in entry["ru"] else None,
                level_code=self.level.code,
                status="published",
            )
        )
        for lang in ("ar", "en"):
            self._add(
                Sentence(group_id=group, lang=lang, text=entry[lang], status="published")
            )
        return russian

    def _item(self, item_type: str, options: dict | None = None, **refs: int) -> None:
        self.position += 1
        self.items.add(
            lesson_id=self.lesson.id,
            item_type=item_type,
            position=self.position,
            options=options,
            **refs,
        )

    def _exercise(self, entry: dict) -> Exercise:
        if entry["kind"] == "fill_blank":
            payload: dict = {}
            correct: dict = {"text": entry["answer"]}
        else:
            ids = "abcdef"
            payload = {
                "options": [
                    {
                        "id": ids[index],
                        "text": text,
                        **({"correct": True, "feedback": entry["feedback"]}
                           if index == entry["correct"] else {}),
                    }
                    for index, text in enumerate(entry["options"])
                ]
            }
            correct = {"id": ids[entry["correct"]]}
        return self._add(
            Exercise(
                kind=entry["kind"],
                answer_mode="client",
                level_code=self.level.code,
                topic_id=self.topic.id,
                lesson_id=self.lesson.id,
                grammar_code=entry.get("grammar"),
                prompt_target=entry["prompt"],
                prompt_explain=entry["explain"],
                payload=payload,
                correct=correct,
                source="authored",
                status="published",
            )
        )

    def run(self) -> SeedResult:
        data = self.data
        self.level = self._one(Level, code=data["level"]["code"]) or self._add(Level(**data["level"]))
        self.topic = self._one(
            Topic, level_code=self.level.code, slug=data["topic"]["slug"]
        ) or self._add(Topic(level_code=self.level.code, status="published", **data["topic"]))

        found = self._one(Lesson, topic_id=self.topic.id, slug=data["lesson"]["slug"])
        if found:
            return SeedResult(lessons={found.slug: found.id}, created=False)

        self.lesson = self._add(
            Lesson(
                topic_id=self.topic.id,
                author_id=self._author().id,
                status="published",
                published_at=datetime.now(UTC),
                **data["lesson"],
            )
        )

        # Step 1: vocabulary.
        words = {w["slug"]: self._concept(w["slug"], w, "noun") for w in data["words"]}
        for word in words.values():
            self._item("vocabulary", lexeme_id=word.id)

        # Step 2: sentences.
        for entry in data["sentences"]:
            sentence = self._sentence(entry)
            for slug in entry["words"]:
                self._add(
                    LexemeSentence(
                        lexeme_id=words[slug].id, sentence_id=sentence.id, role="target"
                    )
                )
            self._item("sentence", sentence_id=sentence.id)

        # Step 3: verbs.
        for entry in data["verbs"]:
            verb = self._concept(entry["slug"], entry, "verb")
            self._add(
                VerbProfile(
                    lexeme_id=verb.id,
                    aspect=entry["aspect"],
                    reflexive=entry["reflexive"],
                    government=entry["government"],
                )
            )
            for (person, number), form in zip(PERSONS, entry["present"], strict=True):
                self._add(
                    VerbForm(
                        verb_lexeme_id=verb.id,
                        tense="present",
                        person=person,
                        number=number,
                        form=plain(form),
                        stressed_form=stressed(form),
                    )
                )
            self._item("verb", {"tenses": ["present"]}, lexeme_id=verb.id)

        # Step 4: the rule.
        for entry in data["grammar"]:
            rule = self._one(GrammarRule, code=entry["code"]) or self._add(
                GrammarRule(
                    code=entry["code"],
                    level_code=self.level.code,
                    title=entry["title"],
                    explanation=entry["explanation"],
                    position=entry["position"],
                    status="published",
                )
            )
            if entry["in_lesson"]:
                self._item("grammar", grammar_rule_id=rule.id)

        # Step 5: listening.
        dialogue = self._add(
            Dialogue(
                topic_id=self.topic.id,
                slug=data["dialogue"]["slug"],
                title=data["dialogue"]["title"],
                level_code=self.level.code,
                status="published",
            )
        )
        for position, line in enumerate(data["dialogue"]["lines"], 1):
            self._add(
                DialogueLine(
                    dialogue_id=dialogue.id,
                    sentence_id=self._sentence(line).id,
                    speaker=line["speaker"],
                    position=position,
                )
            )
        self._item("dialogue", dialogue_id=dialogue.id)

        # Step 6: repetition.
        for entry in data["repetition"]:
            self._item("sentence", {"step": "repeat"}, sentence_id=self._sentence(entry).id)

        # Steps 5 and 7: exercises. The step 8 test is generated by /me/quizzes.
        for entry in data["exercises"]:
            self._item("exercise", exercise_id=self._exercise(entry).id)

        return SeedResult(lessons={self.lesson.slug: self.lesson.id}, created=True)


def author(session: Session) -> UserAccount:
    found = session.scalars(select(UserAccount).filter_by(email=AUTHOR_EMAIL)).first()
    if found:
        return found
    row = UserAccount(
        email=AUTHOR_EMAIL,
        password_hash="!",
        full_name="Content seed",
        role="editor",
        native_lang="ru",
        ui_lang="ru",
        explain_lang="ru",
    )
    session.add(row)
    session.flush()
    return row


def ensure_levels(session: Session) -> None:
    """Create the levels and put them in course order.

    A database seeded before Pre-A1 existed has A1 at position 1. It moves
    out of the way first, because position is UNIQUE and checked per row.
    """
    rows = {row.code: row for row in session.scalars(select(Level))}
    misplaced = [rows[code] for code, position, _ in LEVELS
                 if code in rows and rows[code].position != position]
    for offset, row in enumerate(misplaced, 1):
        row.position = 1000 + offset
    session.flush()
    for code, position, title in LEVELS:
        if code in rows:
            rows[code].position = position
            # New languages are added; a title already edited stays as it is.
            rows[code].title = {**title, **(rows[code].title or {})}
        else:
            session.add(Level(code=code, position=position, title=title))
    session.flush()


def seed(session: Session) -> SeedResult:
    ensure_levels(session)
    writer = author(session)
    lessons: dict[str, int] = {}
    created = False
    for path in FIRST_LESSONS:
        doc = json.loads(path.read_text(encoding="utf8"))
        result = import_lesson(session, doc, writer.id)
        lessons[doc["lesson"]["slug"]] = result.lesson_id
        created |= result.created
    data = json.loads(DATA.read_text(encoding="utf8"))
    university = Seeder(session, data).run()
    lessons.update(university.lessons)
    return SeedResult(lessons=lessons, created=created or university.created)


def main() -> None:
    from ..core.db import get_engine

    with Session(get_engine()) as session:
        result = seed(session)
        session.commit()
    state = "created" if result.created else "already present"
    for slug, lesson_id in result.lessons.items():
        print(f"lesson {lesson_id} {slug}: {state}")


if __name__ == "__main__":
    main()
