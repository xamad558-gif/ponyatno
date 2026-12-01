"""Assembling one published lesson for a learner.

``Model -> Service -> Pydantic -> JSON`` (Д-27). The query count depends on the
kinds of content in the lesson, never on how many items it has: rows are read
per kind with ``= ANY`` and joined here (contract §7).

The translation rule lives in :class:`Languages`: a field falls back on its
own, and every fallback is declared (contract §4, Д-37).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from ...core.constants import LessonItemType, PublishStatus
from ...core.storage import MediaUrls, audio_asset_id, image_asset_id
from .. import schemas
from ..models.curriculum import Lesson, LessonItem, Level, Topic
from ..models.lexical import (
    Concept,
    Lexeme,
    LexemeSentence,
    Sentence,
    VerbForm,
    VerbProfile,
)
from ..models.material import Dialogue, DialogueLine, Exercise, GrammarRule
from ..models.media import ImageSpot, MediaAsset

TENSE_ORDER = {"present": 0, "past": 1, "future": 2}
NUMBER_ORDER = {"sg": 0, "pl": 1}
GENDER_ORDER = {"m": 0, "f": 1, "n": 2, None: 3}


@dataclass
class Languages:
    target: str
    explain: str
    fallback: str | None
    missing: list[schemas.MissingExplanation] = field(default_factory=list)

    @property
    def wanted(self) -> list[str]:
        return [lang for lang in (self.target, self.explain, self.fallback) if lang]

    def choose(self, available: Iterable[str], item_id: int | None, name: str) -> str | None:
        """The language to show for one field, declaring any fallback."""
        available = set(available)
        if self.explain in available:
            return self.explain
        used = self.fallback if self.fallback in available else None
        self.missing.append(
            schemas.MissingExplanation(
                item_id=item_id, field=name, requested_lang=self.explain, used_lang=used
            )
        )
        return used

    def pick(self, values: Mapping[str, str] | None, item_id: int | None, name: str) -> str | None:
        """Choose from a ``{lang: text}`` column. An absent column is not a gap."""
        if not values:
            return None
        lang = self.choose(values, item_id, name)
        return values[lang] if lang else None

    def title(self, values: Mapping[str, str]) -> str:
        return values.get(self.target) or values["ru"]


def _rows_by_id(session: Session, model, ids: Iterable[int]) -> dict:
    wanted = {i for i in ids if i is not None}
    if not wanted:
        return {}
    return {
        row.id: row
        for row in session.scalars(select(model).where(model.id.in_(wanted)))
    }


def published_lesson(session: Session, lesson_id: int) -> tuple[Lesson, Topic, Level] | None:
    """One query. Anything not published is simply not found (contract §5)."""
    row = session.execute(
        select(Lesson, Topic, Level)
        .join(Topic, Lesson.topic_id == Topic.id)
        .join(Level, Topic.level_code == Level.code)
        .where(Lesson.id == lesson_id, Lesson.status == "published")
    ).first()
    return tuple(row) if row else None


class LessonAssembler:
    def __init__(self, session: Session, langs: Languages, media: MediaUrls) -> None:
        self.session = session
        self.langs = langs
        self.media = media

    # --- reading ---------------------------------------------------------------

    def _load(self, lesson: Lesson, items: list[LessonItem]) -> None:
        session = self.session

        def refs(item_type: str, column: str) -> set[int]:
            return {getattr(i, column) for i in items if i.item_type == item_type}

        word_ids = refs(LessonItemType.VOCABULARY, "lexeme_id") | refs(
            LessonItemType.VERB, "lexeme_id"
        )
        self.words: dict[int, tuple[Lexeme, VerbProfile | None, int | None]] = {}
        if word_ids:
            rows = session.execute(
                select(Lexeme, VerbProfile, Concept.image_id)
                .join(Concept, Lexeme.concept_id == Concept.id)
                .outerjoin(VerbProfile, VerbProfile.lexeme_id == Lexeme.id)
                .where(Lexeme.id.in_(word_ids))
            )
            self.words = {word.id: (word, profile, image) for word, profile, image in rows}

        self.forms: dict[int, list[VerbForm]] = defaultdict(list)
        verb_ids = refs(LessonItemType.VERB, "lexeme_id")
        if verb_ids:
            for form in session.scalars(
                select(VerbForm).where(VerbForm.verb_lexeme_id.in_(verb_ids))
            ):
                self.forms[form.verb_lexeme_id].append(form)

        self.exercises = _rows_by_id(session, Exercise, refs(LessonItemType.EXERCISE, "exercise_id"))
        self.rules = _rows_by_id(session, GrammarRule, refs(LessonItemType.GRAMMAR, "grammar_rule_id"))
        self.dialogues = _rows_by_id(session, Dialogue, refs(LessonItemType.DIALOGUE, "dialogue_id"))

        self.lines: dict[int, list[DialogueLine]] = defaultdict(list)
        if self.dialogues:
            for line in session.scalars(
                select(DialogueLine)
                .where(DialogueLine.dialogue_id.in_(self.dialogues))
                .order_by(DialogueLine.position)
            ):
                self.lines[line.dialogue_id].append(line)

        pictures = refs(LessonItemType.SCENE, "media_asset_id") | {
            e.image_id for e in self.exercises.values() if e.image_id
        }
        self.spots: dict[int, list[ImageSpot]] = defaultdict(list)
        if pictures:
            for spot in session.scalars(
                select(ImageSpot)
                .where(ImageSpot.asset_id.in_(pictures))
                .order_by(ImageSpot.position)
            ):
                self.spots[spot.asset_id].append(spot)

        concepts = {word.concept_id for word, _, _ in self.words.values()} | {
            spot.concept_id
            for spots in self.spots.values()
            for spot in spots
            if spot.concept_id
        }
        pairs = {
            profile.aspect_pair_id
            for _, profile, _ in self.words.values()
            if profile and profile.aspect_pair_id
        }
        self.meanings: dict[tuple[int, str], list[Lexeme]] = defaultdict(list)
        self.pair_forms: dict[int, Lexeme] = {}
        if concepts or pairs:
            for word in session.scalars(
                select(Lexeme)
                .where(
                    (Lexeme.concept_id.in_(concepts) & Lexeme.lang.in_(self.langs.wanted))
                    | Lexeme.id.in_(pairs)
                )
                .order_by(Lexeme.position, Lexeme.id)
            ):
                self.meanings[(word.concept_id, word.lang)].append(word)
                if word.id in pairs:
                    self.pair_forms[word.id] = word

        self.example_links: dict[int, list[LexemeSentence]] = defaultdict(list)
        if word_ids:
            for link in session.scalars(
                select(LexemeSentence)
                .join(Sentence, LexemeSentence.sentence_id == Sentence.id)
                .where(
                    LexemeSentence.lexeme_id.in_(word_ids),
                    Sentence.lang == self.langs.target,
                    Sentence.status == PublishStatus.PUBLISHED,
                )
                .order_by(LexemeSentence.position, LexemeSentence.sentence_id)
            ):
                self.example_links[link.lexeme_id].append(link)

        sentence_ids = (
            refs(LessonItemType.SENTENCE, "sentence_id")
            | {line.sentence_id for lines in self.lines.values() for line in lines}
            | {link.sentence_id for links in self.example_links.values() for link in links}
        )
        self.sentences: dict[int, Sentence] = {}
        self.groups: dict[int, dict[str, Sentence]] = defaultdict(dict)
        if sentence_ids:
            source = aliased(Sentence)
            for sentence in session.scalars(
                select(Sentence)
                .join(source, source.group_id == Sentence.group_id)
                .where(source.id.in_(sentence_ids), Sentence.lang.in_(self.langs.wanted))
                .distinct()
            ):
                self.sentences[sentence.id] = sentence
                self.groups[sentence.group_id][sentence.lang] = sentence
            # A sentence in a language nobody asked for still has to be shown.
            absent = sentence_ids - self.sentences.keys()
            self.sentences.update(_rows_by_id(session, Sentence, absent))

        image_ids = (
            pictures
            | {image for _, _, image in self.words.values() if image}
            | {line.image_id for lines in self.lines.values() for line in lines if line.image_id}
            | ({lesson.cover_image_id} if lesson.cover_image_id else set())
            | {
                row["image_id"]
                for e in self.exercises.values()
                for row in (e.payload or {}).get("rows", [])
                if row.get("image_id")
            }
        )
        self.images = _rows_by_id(self.session, MediaAsset, image_ids)

    # --- building blocks ---------------------------------------------------------

    def _audio(self, key: str | None) -> schemas.Media | None:
        if not key:
            return None
        asset_id = audio_asset_id(key)
        return schemas.Media(asset_id=asset_id, url=self.media.url(key, asset_id))

    def _image(self, image_id: int | None, item_id: int | None, name: str) -> schemas.Image | None:
        asset = self.images.get(image_id)
        if asset is None:
            return None
        asset_id = image_asset_id(asset.id)
        return schemas.Image(
            asset_id=asset_id,
            url=self.media.url(asset.storage_key, asset_id),
            width=asset.width,
            height=asset.height,
            alt_explain=self.langs.pick(asset.alt, item_id, f"{name}.alt_explain"),
        )

    def _lexeme(self, word: Lexeme) -> schemas.Lexeme:
        return schemas.Lexeme(
            id=word.id,
            form=word.form,
            stressed_form=word.stressed_form,
            pos=word.pos,
            gender=word.gender,
            plural_form=word.plural_form,
            transliteration=word.transliteration or {},
            audio=self._audio(word.audio_key),
        )

    def _explanations(self, concept_id: int, item_id: int) -> list[schemas.Explanation]:
        available = [
            lang for lang in (self.langs.explain, self.langs.fallback)
            if lang and self.meanings.get((concept_id, lang))
        ]
        lang = self.langs.choose(available, item_id, "explanations")
        if lang is None:
            return []
        return [
            schemas.Explanation(lexeme_id=word.id, form=word.form, note=word.note)
            for word in self.meanings[(concept_id, lang)]
        ]

    def _target(self, sentence: Sentence) -> schemas.TargetText:
        return schemas.TargetText(
            id=sentence.id,
            text=sentence.text,
            stressed_text=sentence.stressed_text,
            marked_text=sentence.marked_text,
            audio=self._audio(sentence.audio_key),
        )

    def _explain(self, sentence: Sentence, item_id: int, name: str) -> schemas.ExplainText | None:
        translations = {
            lang: row for lang, row in self.groups[sentence.group_id].items()
            if lang != sentence.lang
        }
        lang = self.langs.choose(translations, item_id, name)
        if lang is None:
            return None
        return schemas.ExplainText(id=translations[lang].id, text=translations[lang].text)

    def _examples(self, lexeme_id: int, item_id: int) -> list[schemas.Example]:
        examples = []
        for link in self.example_links.get(lexeme_id, []):
            sentence = self.sentences[link.sentence_id]
            examples.append(
                schemas.Example(
                    sentence_group_id=sentence.group_id,
                    target=self._target(sentence),
                    explain=self._explain(sentence, item_id, "examples.explain"),
                    target_lexeme_id=lexeme_id,
                )
            )
        return examples

    # --- items -------------------------------------------------------------------

    def _vocabulary(self, item: LessonItem) -> schemas.VocabularyItem:
        word, _, image = self.words[item.lexeme_id]
        return schemas.VocabularyItem(
            item_id=item.id,
            position=item.position,
            concept_id=word.concept_id,
            lexeme=self._lexeme(word),
            explanations=self._explanations(word.concept_id, item.id),
            image=self._image(image, item.id, "image"),
            examples=self._examples(word.id, item.id),
        )

    def _verb(self, item: LessonItem) -> schemas.VerbItem:
        word, profile, image = self.words[item.lexeme_id]
        options = item.options or {}
        tenses = options.get("tenses")
        persons = options.get("persons")
        numbers = options.get("numbers")

        forms = [
            form for form in self.forms.get(word.id, [])
            if (tenses is None or form.tense in tenses)
            and (persons is None or form.person is None or form.person in persons)
            and (numbers is None or form.number in numbers)
        ]
        forms.sort(key=lambda f: (
            TENSE_ORDER[f.tense], NUMBER_ORDER[f.number], f.person or 0, GENDER_ORDER[f.gender],
        ))

        pair = self.pair_forms.get(profile.aspect_pair_id)
        return schemas.VerbItem(
            item_id=item.id,
            position=item.position,
            concept_id=word.concept_id,
            lexeme=self._lexeme(word),
            explanations=self._explanations(word.concept_id, item.id),
            image=self._image(image, item.id, "image"),
            profile=schemas.VerbProfile(
                aspect=profile.aspect,
                aspect_pair={"lexeme_id": pair.id, "form": pair.form} if pair else None,
                reflexive=profile.reflexive,
                government=profile.government,
            ),
            tenses_in_lesson=sorted({f.tense for f in forms}, key=TENSE_ORDER.__getitem__),
            forms=[
                schemas.VerbForm(
                    id=f.id,
                    tense=f.tense,
                    person=f.person,
                    number=f.number,
                    gender=f.gender,
                    form=f.form,
                    stressed_form=f.stressed_form,
                    audio=self._audio(f.audio_key),
                )
                for f in forms
            ],
            examples=self._examples(word.id, item.id),
        )

    def _sentence(self, item: LessonItem) -> schemas.SentenceItem:
        sentence = self.sentences[item.sentence_id]
        return schemas.SentenceItem(
            item_id=item.id,
            position=item.position,
            sentence_group_id=sentence.group_id,
            target=self._target(sentence),
            explain=self._explain(sentence, item.id, "explain"),
            grammar_code=(item.options or {}).get("grammar_code"),
        )

    def _grammar(self, item: LessonItem) -> schemas.GrammarItem:
        rule = self.rules[item.grammar_rule_id]
        return schemas.GrammarItem(
            item_id=item.id,
            position=item.position,
            grammar_rule_id=rule.id,
            code=rule.code,
            title_target=self.langs.title(rule.title),
            title_explain=self.langs.pick(rule.title, item.id, "title_explain"),
            explanation_explain=self.langs.pick(rule.explanation, item.id, "explanation_explain"),
        )

    def _dialogue(self, item: LessonItem) -> schemas.DialogueItem:
        dialogue = self.dialogues[item.dialogue_id]
        lines = []
        for line in self.lines.get(dialogue.id, []):
            sentence = self.sentences[line.sentence_id]
            point = None
            if line.speaker_x is not None:
                point = schemas.Point(x=float(line.speaker_x), y=float(line.speaker_y))
            lines.append(
                schemas.DialogueLine(
                    position=line.position,
                    speaker=line.speaker,
                    target=self._target(sentence),
                    explain=self._explain(sentence, item.id, f"lines[{line.position}].explain"),
                    image=self._image(line.image_id, item.id, f"lines[{line.position}].image"),
                    speaker_point=point,
                )
            )
        return schemas.DialogueItem(
            item_id=item.id,
            position=item.position,
            dialogue_id=dialogue.id,
            title_target=self.langs.title(dialogue.title),
            title_explain=self.langs.pick(dialogue.title, item.id, "title_explain"),
            audio=self._audio(dialogue.audio_key),
            youtube_id=dialogue.youtube_id,
            lines=lines,
        )

    @staticmethod
    def _validation(exercise: Exercise) -> dict | None:
        """Sent only in client mode: in server mode it would be the answer key."""
        if exercise.answer_mode != "client":
            return None
        correct = exercise.correct
        if "spot" in correct:
            return {"correct_spot": correct["spot"]}
        if "id" in correct:
            return {"correct_option_id": correct["id"]}
        return correct

    def _feedback(self, entry: dict | None, item_id: int, name: str) -> str | None:
        """One wrong-answer explanation in the student's language (Д-35).

        Only the ``{lang: text, error_code}`` form is served: a bare string has
        no language, so it could reach a student in the wrong one.
        """
        if not isinstance(entry, dict):
            return None
        texts = {k: v for k, v in entry.items() if k != "error_code" and isinstance(v, str)}
        return self.langs.pick(texts, item_id, name)

    def _exercise(self, item: LessonItem) -> schemas.ExerciseItem:
        exercise = self.exercises[item.exercise_id]
        payload = exercise.payload
        offered = set(payload.get("spots", []))
        # Explanations go with the answer key: only where the key is sent too.
        client = exercise.answer_mode == "client"
        return schemas.ExerciseItem(
            item_id=item.id,
            position=item.position,
            exercise_id=exercise.id,
            exercise_type=exercise.kind,
            answer_mode=exercise.answer_mode,
            # A fill-in keeps its text with {1}-style gaps in the payload.
            prompt_target=exercise.prompt_target or payload.get("text"),
            prompt_explain=self.langs.pick(exercise.prompt_explain, item.id, "prompt_explain"),
            hint_explain=self.langs.pick(exercise.hint_explain, item.id, "hint_explain"),
            # Built field by field: payload options also carry `correct`.
            options=[
                schemas.ExerciseOption(
                    id=option["id"],
                    text_target=option.get("text"),
                    text_explain=self.langs.pick(option.get("text_explain"), item.id, f"option.{option['id']}"),
                    feedback_explain=self._feedback(option.get("feedback"), item.id, f"option.{option['id']}.feedback")
                    if client else None,
                )
                for option in payload.get("options", [])
            ],
            grammar_code=exercise.grammar_code,
            validation=self._validation(exercise),
            blank_feedback_explain={
                key: text
                for key, entry in (payload.get("feedback") or {}).items()
                if (text := self._feedback(entry, item.id, f"blank.{key}.feedback"))
            } if client and exercise.kind in ("fill_blank", "conjugation") else {},
            image=self._image(exercise.image_id, item.id, "image"),
            spots=[
                schemas.ImageSpot(position=spot.position, x=float(spot.x), y=float(spot.y))
                for spot in self.spots.get(exercise.image_id, [])
                if spot.position in offered
            ],
            rows=[
                schemas.FillRow(text=row["text"], image=self._image(row.get("image_id"), item.id, f"rows[{i}].image"))
                for i, row in enumerate(payload.get("rows", []))
            ],
        )

    def _scene(self, item: LessonItem) -> schemas.SceneItem:
        spots = []
        for spot in self.spots.get(item.media_asset_id, []):
            if spot.concept_id is None:
                continue
            target = self.meanings.get((spot.concept_id, self.langs.target))
            if not target:
                continue
            word = target[0]
            available = [
                lang for lang in (self.langs.explain, self.langs.fallback)
                if lang and self.meanings.get((spot.concept_id, lang))
            ]
            lang = self.langs.choose(available, item.id, f"spots[{spot.position}].explain")
            spots.append(
                schemas.SceneSpot(
                    position=spot.position,
                    x=float(spot.x),
                    y=float(spot.y),
                    concept_id=spot.concept_id,
                    lexeme_id=word.id,
                    form=word.form,
                    stressed_form=word.stressed_form,
                    explain=self.meanings[(spot.concept_id, lang)][0].form if lang else None,
                )
            )
        return schemas.SceneItem(
            item_id=item.id,
            position=item.position,
            image=self._image(item.media_asset_id, item.id, "image"),
            spots=spots,
        )

    # --- the lesson --------------------------------------------------------------

    def build(self, lesson: Lesson, topic: Topic, level: Level) -> schemas.LessonResponse:
        items = list(
            self.session.scalars(
                select(LessonItem)
                .where(LessonItem.lesson_id == lesson.id)
                .order_by(LessonItem.position)
            )
        )
        self._load(lesson, items)

        builders = {
            LessonItemType.VOCABULARY: self._vocabulary,
            LessonItemType.VERB: self._verb,
            LessonItemType.SENTENCE: self._sentence,
            LessonItemType.GRAMMAR: self._grammar,
            LessonItemType.DIALOGUE: self._dialogue,
            LessonItemType.EXERCISE: self._exercise,
            LessonItemType.SCENE: self._scene,
        }
        langs = self.langs
        title_explain = langs.pick(lesson.title, None, "title_explain")
        explain_used = next(
            (lang for lang in (langs.explain, langs.fallback) if lang in lesson.title), None
        )
        response = dict(
            lesson_id=lesson.id,
            revision=lesson.revision,
            published_at=_utc(lesson.published_at),
            level=schemas.LevelRef(
                code=level.code,
                title_target=langs.title(level.title),
                title_explain=langs.pick(level.title, None, "level.title_explain"),
            ),
            topic=schemas.TopicRef(
                id=topic.id,
                slug=topic.slug,
                title_target=langs.title(topic.title),
                title_explain=langs.pick(topic.title, None, "topic.title_explain"),
            ),
            title_target=langs.title(lesson.title),
            title_explain=title_explain,
            objective_explain=langs.pick(lesson.objective, None, "objective_explain"),
            cover_image=self._image(lesson.cover_image_id, None, "cover_image"),
            items=[builders[item.item_type](item) for item in items],
        )
        return schemas.LessonResponse(
            **response,
            lang=schemas.LangInfo(
                target=langs.target,
                explain_requested=langs.explain,
                explain_used=explain_used,
                fallback_lang=langs.fallback,
                missing_explanations=langs.missing,
            ),
        )


def _utc(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
