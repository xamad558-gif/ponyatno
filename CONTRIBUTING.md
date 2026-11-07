# Contributing to Понятно

## Before starting

1. Read `docs/PROJECT_CONTEXT.md`, and `docs/OWNERSHIP.md`.
2. Select the functional owner, not a frontend/backend owner.
3. Link the work to a requirement in `docs/REQUIREMENTS_TRACEABILITY.md`.
4. Confirm that the branch does not depend on `_legacy_russian_life_clone_backup`.

## Branches

- `content/<issue>-<topic>` — owned by `@xamad558-gif`.
- `training/<issue>-<topic>` — owned by `@abouelkomsan10`.
- `shared/<issue>-<topic>` — requires one named primary owner and both specialist reviews.

Keep changes coherent and reviewable. Do not combine unrelated cleanup with feature work.

## Commit and pull-request evidence

Each developer commits and opens pull requests through their own GitHub account. A pull request must state:

- requirement and user outcome;
- functional owner and branch path;
- changed contracts or migrations;
- security, privacy, accessibility, multilingual, and RTL impact;
- checks actually run and their results;
- checks not run and why;
- rollback or recovery notes for risky changes.

## Review route

```text
content change  -> content reviewer   -> joint review
training change -> training reviewer -> joint review
shared change   -> both reviewers          -> joint review
```

The reviewers are read-only. Developers implement fixes in their own branches.

## Evidence rule

Use these requirement states consistently:

- `IMPLEMENTED_VERIFIED`
- `IMPLEMENTED_NEEDS_FIX`
- `PARTIAL`
- `MISSING`
- `BLOCKED_EXTERNAL`
- `NOT_APPLICABLE`

Only use `IMPLEMENTED_VERIFIED` when the repository or a reproducible command provides evidence. Never report a test as passed when it was not run.

## Definition of done

Apply the relevant gates in `docs/QUALITY_GATES.md`. A user-facing change must also satisfy `docs/USER_EXPERIENCE_STANDARD.md`. A material architectural decision requires an ADR under `docs/adr/`.

