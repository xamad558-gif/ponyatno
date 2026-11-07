"""The first demonstration lesson, «В университете».

    python -m server.content.seed

Running it twice changes nothing: an existing lesson is left alone. Russian is
written once with stress marks and ``[..]`` around the changing part; the plain
forms are derived here, so they cannot disagree with the CHECKs (Д-34, Д-42).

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
from .models.material import Dialogue, DialogueLine, Exercise, GrammarRule
from .services.lesson_item import LessonItemService

DATA = Path(__file__).parent / "seed_data" / "university_lesson.json"
STRESS = "́"
AUTHOR_EMAIL = "content-seed@ponyatno.local"
PERSONS = [(1, "sg"), (2, "sg"), (3, "sg"), (1, "pl"), (2, "pl"), (3, "pl")]


@dataclass
class SeedResult:
    lesson_id: int
    created: bool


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
        return self._one(UserAccount, email=AUTHOR_EMAIL) or self._add(
            UserAccount(
                email=AUTHOR_EMAIL,
                password_hash="!",
                full_name="Content seed",
                role="editor",
                native_lang="ru",
                ui_lang="ru",
                explain_lang="ru",
            )
        )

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
            return SeedResult(lesson_id=found.id, created=False)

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

        return SeedResult(lesson_id=self.lesson.id, created=True)


def seed(session: Session) -> SeedResult:
    data = json.loads(DATA.read_text(encoding="utf8"))
    return Seeder(session, data).run()


def main() -> None:
    from ..core.db import get_engine

    with Session(get_engine()) as session:
        result = seed(session)
        session.commit()
    state = "created" if result.created else "already present"
    print(f"lesson {result.lesson_id}: {state}")


if __name__ == "__main__":
    main()
