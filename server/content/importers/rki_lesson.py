"""Import one lesson file in the ``rki-lesson/1`` format.

The file is written and checked before it reaches the database; this module
only turns slugs into rows. A word or rule that already exists is reused, so
a later lesson can point at a word taught earlier.

Step 8 (the lesson test) is stored as ``answer_mode='server'`` exercises of
the lesson but gets no lesson item: quiz questions are served by
``/me/quizzes``, never by the lesson endpoint, because they carry the answer.

A lesson already in the database is left alone, except that new pictures and
sounds are attached. A file whose ``lesson.revision`` is higher than the
stored one replaces the lesson's content: its items are rebuilt from the file,
an exercise that did not change keeps its row (and the answers that point at
it), and an exercise the file no longer has is withdrawn (Д-52) instead of being
deleted, so old answers and quizzes still find it. The lesson keeps its
id, so progress and homework stay with it; the new revision makes students
start a new attempt. A lesson an editor has opened (draft or review) is never
replaced from a file. Decision Д-60.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models.curriculum import Lesson, LessonItem, Level, Topic
from ..models.lexical import (
    Concept,
    Lexeme,
    LexemeSentence,
    Sentence,
    VerbForm,
    VerbProfile,
    sentence_group_seq,
)
from ..models.material import Dialogue, DialogueLine, Exercise, GrammarRule
from ..models.media import ImageSpot, MediaAsset
from ..services.lesson_item import LessonItemService

FORMAT = "rki-lesson/1"
MIME = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".svg": "image/svg+xml"}
TEST_STEP = 8
CHOICE_KINDS = {"mcq", "listen"}
# A conjugation is a fill-in laid out as a table: one row per person.
COPIED_KINDS = {"fill_blank", "conjugation", "match", "order"}


def present(**fields):
    """Leave out what the file does not give.

    A JSONB column set to ``None`` stores the JSON value ``null``, not SQL
    NULL, and the language-map CHECKs reject it.
    """
    return {name: value for name, value in fields.items() if value is not None}


class LessonFileError(ValueError):
    """The file cannot be imported as it is."""


@dataclass
class ImportResult:
    lesson_id: int
    created: bool
    replaced: bool = False


class RkiLessonImporter:
    def __init__(self, session: Session, doc: dict, author_id: int) -> None:
        if doc.get("format") != FORMAT:
            raise LessonFileError(f"expected format {FORMAT!r}")
        self.session = session
        self.doc = doc
        self.author_id = author_id
        self.meta = doc["lesson"]
        self.langs = self.meta["explain_langs"]
        self.words: dict[str, Lexeme] = {}
        self.sentences: dict[str, Sentence] = {}
        self.rules: dict[str, GrammarRule] = {}
        self.dialogues: dict[str, Dialogue] = {}
        self.exercises: dict[str, Exercise] = {}

    # -- helpers -----------------------------------------------------------

    def _one(self, model, **filters):
        return self.session.scalars(select(model).filter_by(**filters)).first()

    def _add(self, row):
        self.session.add(row)
        self.session.flush()
        return row

    def _next_position(self, column, **filters) -> int:
        query = select(func.max(column))
        for name, value in filters.items():
            query = query.where(getattr(column.class_, name) == value)
        return (self.session.scalar(query) or 0) + 1

    def _texts(self, entry: dict) -> dict:
        return {lang: entry[lang] for lang in ("ru", *self.langs) if lang in entry}

    # -- blocks ------------------------------------------------------------

    def _topic(self) -> Topic:
        data = self.meta["topic"]
        return self._one(Topic, level_code=self.level.code, slug=data["slug"]) or self._add(
            Topic(
                level_code=self.level.code,
                slug=data["slug"],
                title=data["title"],
                position=data.get("position")
                or self._next_position(Topic.position, level_code=self.level.code),
                status="published",
            )
        )

    def _concept(self, entry: dict) -> Lexeme:
        concept = self._one(Concept, slug=entry["slug"])
        if concept is not None:
            russian = self._one(Lexeme, concept_id=concept.id, lang="ru")
            if russian is None:
                raise LessonFileError(f"concept {entry['slug']!r} has no Russian lexeme")
            return russian
        ru = entry["ru"]
        concept = self._add(
            Concept(slug=entry["slug"], topic_id=self.topic.id, level_code=self.level.code)
        )
        russian = self._add(
            Lexeme(**present(
                concept_id=concept.id,
                lang="ru",
                form=ru["form"],
                stressed_form=ru.get("stressed_form"),
                pos=ru["pos"],
                gender=ru.get("gender"),
                plural_form=ru.get("plural_form"),
                transliteration=ru.get("transliteration"),
            ))
        )
        note = entry.get("note") or {}
        for lang in self.langs:
            for position, meaning in enumerate(entry[lang], 1):
                self._add(
                    Lexeme(
                        concept_id=concept.id,
                        lang=lang,
                        form=meaning["form"],
                        pos=ru["pos"],
                        position=position,
                        note=note.get(lang) if position == 1 else None,
                    )
                )
        return russian

    def _verb(self, entry: dict) -> None:
        lexeme = self.words[entry["concept"]]
        if self._one(VerbProfile, lexeme_id=lexeme.id):
            return
        profile = entry["profile"]
        self._add(
            VerbProfile(
                lexeme_id=lexeme.id,
                aspect=profile["aspect"],
                reflexive=profile.get("reflexive", False),
                government=profile.get("government"),
                conjugation_pattern=profile.get("conjugation_pattern"),
                is_irregular=profile.get("is_irregular", False),
            )
        )
        for form in entry["forms"]:
            self._add(
                VerbForm(
                    verb_lexeme_id=lexeme.id,
                    tense=form["tense"],
                    person=form.get("person"),
                    number=form["number"],
                    gender=form.get("gender"),
                    form=form["form"],
                    stressed_form=form.get("stressed_form"),
                )
            )

    def _verb_form(self, ref: str) -> VerbForm:
        """``"uchitsya:present:1:sg"`` or ``"uchitsya:past::sg:f"``."""
        concept, tense, person, number, *gender = ref.split(":")
        found = self._one(
            VerbForm,
            verb_lexeme_id=self.words[concept].id,
            tense=tense,
            person=int(person) if person else None,
            number=number,
            gender=gender[0] if gender else None,
        )
        if found is None:
            raise LessonFileError(f"verb form {ref!r} is not defined")
        return found

    def _sentence(self, entry: dict) -> Sentence:
        ru = entry["ru"]
        russian = self._one(Sentence, lang="ru", text=ru["text"])
        if russian is None:
            group = self.session.execute(sentence_group_seq.next_value()).scalar_one()
            russian = self._add(
                Sentence(
                    group_id=group,
                    lang="ru",
                    text=ru["text"],
                    stressed_text=ru.get("stressed_text"),
                    # «[..]» around the part that changes, as in «университе́т[е]»
                    **present(marked_text=ru.get("marked_text")),
                    level_code=self.level.code,
                    status="published",
                )
            )
            for lang in self.langs:
                self._add(
                    Sentence(group_id=group, lang=lang, text=entry[lang]["text"], status="published")
                )
        for link in entry.get("lexemes", []):
            lexeme = self.words[link["concept"]]
            if self.session.get(LexemeSentence, (lexeme.id, russian.id)) is None:
                self._add(
                    LexemeSentence(lexeme_id=lexeme.id, sentence_id=russian.id, role=link["role"])
                )
        return russian

    def _rule(self, entry: dict) -> GrammarRule:
        return self._one(GrammarRule, code=entry["code"]) or self._add(
            GrammarRule(
                code=entry["code"],
                level_code=self.level.code,
                title=self._texts(entry["title"]),
                **present(explanation=entry.get("explanation")),
                position=self._next_position(GrammarRule.position, level_code=self.level.code),
                status="published",
            )
        )

    def _dialogue(self, entry: dict) -> Dialogue:
        found = self._one(Dialogue, topic_id=self.topic.id, slug=entry["slug"])
        if found:
            return found
        dialogue = self._add(
            Dialogue(
                topic_id=self.topic.id,
                slug=entry["slug"],
                title=self._texts(entry["title"]),
                level_code=self.level.code,
                status="published",
            )
        )
        for position, line in enumerate(entry["lines"], 1):
            self._add(
                DialogueLine(
                    dialogue_id=dialogue.id,
                    sentence_id=self.sentences[line["sentence"]].id,
                    speaker=line["speaker"],
                    position=position,
                )
            )
        return dialogue

    def _exercise(self, entry: dict) -> Exercise:
        row = self._exercise_row(entry)
        same = next((old for old in self.old_exercises if self._same_exercise(old, row)), None)
        if same is None:
            return self._add(row)
        self.old_exercises.remove(same)
        same.status, same.withdrawn_at = "published", None
        return same

    # What a student sees and how the answer is checked. Two rows equal in
    # these are the same exercise, whatever their ids.
    EXERCISE_FIELDS = ("kind", "answer_mode", "grammar_code", "lexeme_id", "verb_form_id", "image_id",
                       "prompt_target", "prompt_explain", "hint_explain", "payload", "correct")

    @classmethod
    def _same_exercise(cls, old: Exercise, new: Exercise) -> bool:
        return all(getattr(old, name) == getattr(new, name) for name in cls.EXERCISE_FIELDS)

    def _exercise_row(self, entry: dict) -> Exercise:
        kind = entry["kind"]
        source = entry.get("payload") or {}
        if kind in CHOICE_KINDS:
            feedback = entry.get("feedback") or {}
            payload = {
                "options": [
                    {**option, **({"feedback": feedback[option["id"]]} if option["id"] in feedback else {})}
                    for option in source["options"]
                ]
            }
            if "sentence" in source:
                payload["sentence_id"] = self.sentences[source["sentence"]].id
            correct = {"id": entry["correct"]["option_id"]}
        elif kind == "locate":
            # A numbered point on one of the lesson's scenes: the payload lists
            # the numbers offered, `correct` names one of them.
            spots = {spot["position"] for spot in self._scene_spec(entry["scene"])["spots"]}
            payload, correct = {"spots": list(source["spots"])}, {"spot": entry["correct"]["spot"]}
            if not set(payload["spots"]) <= spots or correct["spot"] not in payload["spots"]:
                raise LessonFileError(f"exercise {entry['slug']!r}: its spots must be on scene {entry['scene']!r}")
        elif kind in COPIED_KINDS:
            payload, correct = dict(source), dict(entry["correct"])
            if "rows" in payload:
                payload["rows"] = self._rows(entry)
            if entry.get("feedback"):
                payload["feedback"] = entry["feedback"]
            self._check_tiles(entry, payload, correct)
        else:
            raise LessonFileError(f"exercise kind {kind!r} is not supported by the importer yet")

        concept = entry.get("concept")
        verb_form = entry.get("verb_form")
        return Exercise(**present(
                kind=kind,
                answer_mode=entry["answer_mode"],
                level_code=self.level.code,
                topic_id=self.topic.id,
                lesson_id=self.lesson.id,
                grammar_code=entry.get("grammar_code"),
                lexeme_id=self.words[concept].id if concept else None,
                verb_form_id=self._verb_form(verb_form).id if verb_form else None,
                image_id=(self._scene(entry["scene"]).id if kind == "locate"
                          else self._picture(entry["image"]).id if entry.get("image") else None),
                prompt_target=entry.get("prompt_target"),
                prompt_explain=entry.get("prompt_explain"),
                hint_explain=entry.get("hint_explain"),
                payload=payload,
                correct=correct,
                source="authored",
                status="published",
            ))

    @staticmethod
    def _check_tiles(entry: dict, payload: dict, correct: dict) -> None:
        """A match joins each Russian word to one meaning; an order uses every word once.

        Russian words are options with `text`, meanings options with
        `text_explain` only, so the student's language picks the meaning.
        """
        ids = [option["id"] for option in payload.get("options", [])]
        problem = None
        if entry["kind"] == "match":
            words = {o["id"] for o in payload["options"] if o.get("text")}
            meanings = set(ids) - words
            pairs = correct.get("pairs", {})
            if set(pairs) != words or sorted(pairs.values()) != sorted(meanings):
                problem = "its pairs must join every word to a different meaning"
        elif entry["kind"] == "order":
            orders = [correct.get("order", [])] + correct.get("also", [])
            if any(sorted(order) != sorted(ids) for order in orders):
                problem = "each order must use every word once"
        if len(ids) != len(set(ids)):
            problem = "option ids repeat"
        if problem:
            raise LessonFileError(f"exercise {entry['slug']!r}: {problem}")

    def _item_refs(self, item: dict) -> dict[str, int]:
        ref, kind = item["ref"], item["item_type"]
        if kind in ("vocabulary", "verb"):
            return {"lexeme_id": self.words[ref].id}
        if kind == "sentence":
            return {"sentence_id": self.sentences[ref].id}
        if kind == "grammar":
            return {"grammar_rule_id": self.rules[ref].id}
        if kind == "dialogue":
            return {"dialogue_id": self.dialogues[ref].id}
        if kind == "exercise":
            return {"exercise_id": self.exercises[ref].id}
        if kind == "scene":
            return {"media_asset_id": self._scene(ref).id}
        raise LessonFileError(f"item type {kind!r} is not supported")

    # -- run -----------------------------------------------------------------

    # --- pictures --------------------------------------------------------------
    #
    # A word's picture and a dialogue's scene (shown with its first line). The
    # file lives under server/content/media/ at ``file``; the row is shared by
    # every lesson that points at the same file. Pictures are attached also when
    # the lesson is already in the database, and never replace one already set.

    def _picture(self, spec: dict) -> MediaAsset:
        key = spec["file"]
        found = self._one(MediaAsset, storage_key=key)
        if found:
            return found
        suffix = key[key.rfind("."):].lower()
        if suffix not in MIME:
            raise LessonFileError(f"picture {key!r}: unknown file type")
        return self._add(
            MediaAsset(
                storage_key=key,
                mime=MIME[suffix],
                width=spec.get("width"),
                height=spec.get("height"),
                **present(alt=spec.get("alt")),
                source=spec["source"],
                license=spec["license"],
                status="published",
            )
        )

    # A scene is a picture with numbered points, each pointing at a word of the
    # course. The points belong to the picture (image_spot.asset_id), so they are
    # written once, the first time the picture is imported.

    def _scene_spec(self, slug: str) -> dict:
        for scene in self.doc.get("scenes", []):
            if scene["slug"] == slug:
                return scene
        raise LessonFileError(f"scene {slug!r} is not in the file")

    def _scene(self, slug: str) -> MediaAsset:
        spec = self._scene_spec(slug)
        picture = self._picture(spec["image"])
        if self._one(ImageSpot, asset_id=picture.id) is None:
            for spot in spec["spots"]:
                concept = self._one(Concept, slug=spot["concept"])
                if concept is None:
                    raise LessonFileError(f"scene {slug!r}: no concept {spot['concept']!r}")
                self._add(ImageSpot(asset_id=picture.id, position=spot["position"],
                                    x=spot["x"], y=spot["y"], concept_id=concept.id))
        return picture

    def _rows(self, entry: dict) -> list[dict]:
        """A fill-in's words, each with its gaps and the id of its picture."""
        rows = entry["payload"]["rows"]
        found = [gap for row in rows for gap in re.findall(r"\{(\w+)\}", row["text"])]
        if sorted(found) != sorted(entry["payload"]["blanks"]):
            raise LessonFileError(f"exercise {entry['slug']!r}: the rows must hold each gap exactly once")
        return [
            {"text": row["text"], "image_id": self._picture(row["image"]).id if row.get("image") else None}
            for row in rows
        ]

    def _attach_pictures(self, lesson: Lesson) -> None:
        for entry in self.doc.get("concepts", []):
            if not entry.get("image"):
                continue
            concept = self._one(Concept, slug=entry["slug"])
            if concept is not None and concept.image_id is None:
                concept.image_id = self._picture(entry["image"]).id
        for entry in self.doc.get("dialogues", []):
            if not entry.get("image"):
                continue
            dialogue = self._one(Dialogue, topic_id=self.topic.id, slug=entry["slug"])
            if dialogue is None:
                continue
            first = self._one(DialogueLine, dialogue_id=dialogue.id, position=1)
            if first is not None and first.image_id is None:
                first.image_id = self._picture(entry["image"]).id
        # An exercise is found through its lesson item: exercises have no slug of their own.
        positions = {
            item["ref"]: item["position"]
            for item in self.doc["items"]
            if item["item_type"] == "exercise" and item["step"] != TEST_STEP
        }
        for entry in self.doc.get("exercises", []):
            if not entry.get("image") or entry["slug"] not in positions:
                continue
            item = self._one(LessonItem, lesson_id=lesson.id, position=positions[entry["slug"]])
            exercise = self.session.get(Exercise, item.exercise_id) if item and item.exercise_id else None
            if exercise is not None and exercise.image_id is None:
                exercise.image_id = self._picture(entry["image"]).id
        # A fill-in imported before it was split into rows gets its rows.
        for entry in self.doc.get("exercises", []):
            if "rows" not in entry.get("payload", {}) or entry["slug"] not in positions:
                continue
            item = self._one(LessonItem, lesson_id=lesson.id, position=positions[entry["slug"]])
            exercise = self.session.get(Exercise, item.exercise_id) if item and item.exercise_id else None
            if exercise is not None and "rows" not in exercise.payload:
                exercise.payload = {**exercise.payload, "rows": self._rows(entry)}
        self.session.flush()

    # Recordings: ``ru.audio`` on a concept or a sentence names a file under
    # server/content/media/ (``audio/unit1/w_mama.mp3``). The path is the
    # ``audio_key`` the lesson contract turns into a URL. Like pictures, a
    # recording is attached also to a lesson already in the database and never
    # replaces one already set.

    def _attach_audio(self) -> None:
        for entry in self.doc.get("concepts", []):
            key = entry["ru"].get("audio")
            concept = self._one(Concept, slug=entry["slug"]) if key else None
            russian = self._one(Lexeme, concept_id=concept.id, lang="ru") if concept else None
            if russian is not None and russian.audio_key is None:
                russian.audio_key = key
        for entry in self.doc.get("sentences", []):
            key = entry["ru"].get("audio")
            russian = self._one(Sentence, lang="ru", text=entry["ru"]["text"]) if key else None
            if russian is not None and russian.audio_key is None:
                russian.audio_key = key
        self.session.flush()

    def run(self) -> ImportResult:
        self.level = self._one(Level, code=self.meta["level"])
        if self.level is None:
            raise LessonFileError(f"level {self.meta['level']!r} does not exist")
        self.topic = self._topic()

        found = self._one(Lesson, topic_id=self.topic.id, slug=self.meta["slug"])
        revision = self.meta.get("revision", 1)
        if found and (revision <= found.revision or found.status != "published"):
            self._attach_pictures(found)
            self._attach_audio()
            return ImportResult(lesson_id=found.id, created=False)
        if found:
            self._replace(found, revision)
            return ImportResult(lesson_id=found.id, created=False, replaced=True)

        self.lesson = self._add(
            Lesson(
                topic_id=self.topic.id,
                slug=self.meta["slug"],
                title=self.meta["title"],
                **present(objective=self.meta.get("objective")),
                position=self.meta["position"],
                author_id=self.author_id,
                status="published",
                published_at=datetime.now(UTC),
                revision=revision,
            )
        )
        self.old_exercises: list[Exercise] = []
        self._build()
        return ImportResult(lesson_id=self.lesson.id, created=True)

    def _replace(self, lesson: Lesson, revision: int) -> None:
        """Rebuild a published lesson from a newer file, keeping its id."""
        self.lesson = lesson
        lesson.title = self.meta["title"]
        lesson.objective = self.meta.get("objective")
        lesson.position = self.meta["position"]
        lesson.revision = revision
        for item in self.session.scalars(select(LessonItem).filter_by(lesson_id=lesson.id)):
            self.session.delete(item)
        self.session.flush()
        self.old_exercises = list(self.session.scalars(
            select(Exercise).filter_by(lesson_id=lesson.id).order_by(Exercise.id)))
        self._build()
        # Published is withdrawn, never deleted (Д-52); a draft stays a draft.
        now = datetime.now(UTC)
        for gone in self.old_exercises:
            if gone.status == "published":
                gone.status, gone.withdrawn_at = "withdrawn", now
        self.session.flush()

    def _build(self) -> None:
        doc = self.doc
        self.words = {c["slug"]: self._concept(c) for c in doc.get("concepts", [])}
        for verb in doc.get("verbs", []):
            self._verb(verb)
        self.sentences = {s["slug"]: self._sentence(s) for s in doc.get("sentences", [])}
        self.rules = {g["code"]: self._rule(g) for g in doc.get("grammar_rules", [])}
        self.dialogues = {d["slug"]: self._dialogue(d) for d in doc.get("dialogues", [])}
        self.exercises = {e["slug"]: self._exercise(e) for e in doc.get("exercises", [])}

        service = LessonItemService(self.session)
        for item in doc["items"]:
            if item["step"] == TEST_STEP:
                continue
            service.add(
                lesson_id=self.lesson.id,
                item_type=item["item_type"],
                position=item["position"],
                options={**(item.get("options") or {}), "step": item["step"]},
                **self._item_refs(item),
            )
        self._attach_pictures(self.lesson)
        self._attach_audio()


def import_lesson(session: Session, doc: dict, author_id: int) -> ImportResult:
    return RkiLessonImporter(session, doc, author_id).run()
