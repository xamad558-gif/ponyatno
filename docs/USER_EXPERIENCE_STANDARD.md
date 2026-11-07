# Multilingual learning experience standard

The current interface design reference is [`DESIGN_REFERENCE.md`](DESIGN_REFERENCE.md), grounded in the seven-screen `TestDesigns/Дизайн_5_направлений/5-Parallel/` prototype. Use its layout and journey examples when designing screens, while applying the product requirements below as acceptance criteria.

## Supported interface languages and current learning direction

- The initial interface locales are Arabic (`ar`), English (`en`), and French (`fr`) for learner and teacher journeys. The current course teaches Russian.
- Arabic layouts use RTL; English and French layouts use LTR. Russian examples stay LTR and retain stress marks in every interface locale.
- Translate navigation, controls, feedback, validation, loading, empty, and error states for each supported locale. Test text expansion and mixed-script punctuation; a language selector by itself is not acceptance evidence.
- The Russian-language teacher prototype in `TestDesigns` is a layout reference only; it does not establish Russian as a supported interface locale in this release.
- A future course that teaches a foreign language to Russian-speaking learners is outside current scope. See [`ADR 0002`](adr/0002-interface-locales-and-learning-direction.md).

## Core principles

- The learner always knows the current level, lesson objective, task state, and next action.
- Errors teach: feedback explains the mistake and the correction without exposing internal system details.
- Progress is specific and honest; avoid fake precision or reward patterns that hide learning gaps.
- Russian content remains primary while explanations adapt to the learner's interface language.

## Multilingual content

- Store language/locale metadata with content rather than inferring it from UI state.
- Avoid hardcoded user-facing strings in components.
- Support Unicode normalization and mixed Cyrillic, Latin, and Arabic text.
- Define fallback behavior when a translation is missing; never silently show an unrelated language.
- Keep Russian examples, translations, transliteration, grammar notes, and answer keys as distinct fields when the frozen schema permits.
- Display Russian stress marks and pronunciation cues consistently when supplied by content.

## Arabic and RTL

- Apply `dir="rtl"` at the correct layout boundary, not as a cosmetic text alignment toggle.
- Preserve LTR rendering for URLs, email addresses, code, identifiers, numeric sequences, and Russian snippets when appropriate.
- Test mixed Arabic/Russian lines, forms, tables, breadcrumbs, dialogs, and feedback messages.
- Mirror navigation affordances only when their meaning is spatial; do not blindly mirror media controls or culturally directional icons.
- Keep input cursor, selection, punctuation, and validation placement usable in mixed-direction fields.

## Accessibility

- All core journeys work with a keyboard.
- Visible focus is never removed without an equivalent replacement.
- Controls have programmatic names and state.
- Errors are associated with their fields and announced appropriately.
- Color is not the only indicator of correctness or progress.
- Text scaling, contrast, touch targets, and reduced-motion preferences are supported.
- Audio learning includes transcripts or an equivalent accessible alternative where pedagogically appropriate.

## Listening and recording

- Show loading, buffering, playing, paused, recording, processing, uploaded, failed, and retry states clearly.
- Request microphone permission only in context and explain why it is needed.
- State what is recorded, where it is sent, who can access it, and how long it is retained before capture begins.
- Prevent duplicate uploads and make retry behavior safe.
- Do not imply automatic pronunciation scoring is authoritative unless it has documented evaluation evidence.

## Learning feedback

- Separate correctness, explanation, and next step.
- Preserve a learner's attempt before revealing the answer when the exercise design requires it.
- Progress updates must be transactionally consistent with accepted attempts.
- Adaptive-review recommendations must be explainable at the product level without exposing sensitive internals.
- Teacher dashboards must distinguish observed data from inferred recommendations.

## Acceptance evidence

For each critical learner or teacher journey, capture:

- supported locale and direction;
- keyboard-only result;
- screen-reader/semantic result;
- loading, empty, error, and retry behavior;
- small-screen behavior;
- slow/offline network behavior when applicable;
- privacy/permission messaging for recordings;
- automated tests and manual checks actually performed.

