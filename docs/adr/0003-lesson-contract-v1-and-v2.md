# ADR 0003: Lesson contract v1 and v2

- Status: Accepted 24.11.2026; the training track (`@abouelkomsan10`) agreed in writing, decision log Д-59
- Date: 2026-11-07
- Closes: R2

## Context

Migration 003 added the `scene` lesson item and the `locate` exercise kind. The contract log called this non-breaking because clients must skip an unknown `type`.

That is not true for a client built on the earlier contract. Its item union rejects `scene` with `union_tag_invalid`. Skipping unknown types would not help anyway: `locate` arrives inside the known `exercise` type and is rejected with `literal_error`. The contract's own rule says a breaking change requires `/api/v2/`.

## Decision

1. `/api/v2/content/lessons/{id}` serves the contract with pictures, documented in `docs/design/api-contract-v2.md`.
2. `/api/v1/content/lessons/{id}` stays available and returns the same lesson without `scene` items and `locate` exercises.
3. Both versions share one assembler. v1 is a filter on the v2 result, not a second implementation.
4. In v1, `position` keeps its stored value, so gaps can appear. `item_id` and `position` must mean the same thing in both versions because the training subsystem stores them.
5. In v1, declared translation gaps for dropped items are removed, and so are gaps with no `item_id`, which v1 does not allow.
6. New clients, including the web client, use v2.

## Consequences

- A v1 client sees a lesson with fewer steps than the author wrote. Lessons that depend on pictures should be read through v2.
- `ETag` has the same format in both versions. The URL separates them, so a tag from one version is not sent to the other.
- v1 can be removed once no client uses it. That removal needs its own decision.

## Verification

`tests/contract/test_lesson_endpoint.py` runs an independent model of the earlier client (`tests/contract/old_consumer.py`): it rejects v2 with both errors above and reads v1.

## Addendum 2026-11-24: wrong-answer explanations in v2

v2 adds `options[].feedback_explain` and, for `fill_blank`, `blank_feedback_explain` (Д-35): why an answer is wrong, in the student's language. They are sent only in client mode, where `validation` already carries the answer. In v1 they stay empty (`null` and `{}`), so a v1 client never receives the texts. Approved by the training track on 2026-11-24 at `e746196` (pull request #5), as every contract change must be.
