# ADR 0002: Initial interface locales and learning direction

- Status: Accepted product-scope decision; implementation evidence pending
- Date: 2026-10-28
- Decision source: User direction in this task
- Review: Both academic tracks and joint review still required before any cross-track contract change or merge

## Context

Понятно serves foreign students learning Russian. The current `Параллель` prototype demonstrates Arabic alongside Russian and shows a Russian teacher screen. Those examples do not define the complete set of supported interface languages or a second teaching direction.

## Decision for the current project

1. The initial **interface locales** are Arabic (`ar`), English (`en`), and French (`fr`) across learner and teacher-facing UI. Arabic uses RTL; English and French use LTR.
2. The initial **learning direction** is from those learners' interface/explanation languages **to Russian**. Russian lesson text, examples, stress marks, audio, and answers remain Russian learning content, not a fourth interface locale.
3. Keep interface locale, explanation/content language, and target learning language conceptually distinct in designs and implementation. Do not infer one solely from another. The exact persistence/API representation remains subject to the frozen baseline and future reviewed contracts.
4. Teaching Arabic, English, French, or another foreign language **to a Russian-speaking learner** is a possible future direction. It is **outside the current graduation-project scope**. Do not add reverse-direction lessons, UI flows, tables, endpoints, tests, or delivery promises under this decision.

## Consequences and acceptance

- The Arabic learner screens and Russian teacher screen in `TestDesigns` remain visual/interaction references. The teacher screen's Russian interface text is prototype content, not proof that Russian is a supported release locale; the actual teacher UI must follow the approved locale set.
- Future UI designs must show how the same journey works in `ar`, `en`, and `fr`, including text expansion, keyboard order, mixed Cyrillic and Latin or Arabic text, accessible names, and locale-specific number/date formatting.
- A visible language selector alone is insufficient evidence of support. Each locale needs translated controls, validation and empty/error states, and a documented missing-translation behavior.
- Preserve a clean distinction that could permit a later reverse-direction project decision, but do not build or validate that direction now.
- No current backend table count, migration, or frozen endpoint contract changes are authorized by this ADR.

## Amendment 2026-11-07 (R8)

Decided by `@xamad558-gif`: **Д-32 prevails for staff interfaces.** The teacher and content-editor UI is Russian only. The learner UI uses `ar`, `en`, and `fr`. Points 1 and the first consequence above apply to the learner UI. `explain_lang = 'ru'` on a teacher account is not a UI setting; `ui_lang` stays separate. No schema change.

## Revisit

The reverse direction requires a separate scope decision after the current Russian-learning path is implemented and evaluated, including content ownership, pedagogy, contracts, data migration, and teacher workflows.
