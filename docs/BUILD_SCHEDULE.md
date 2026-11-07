# Build schedule and GitHub backlog

Planning baseline: 2026-10-14  
Execution window: 2026-10-19 through 2026-12-27  
Repository model: one GitHub repository; each developer authors commits and pull requests with their own account.

This is the initial execution plan, not evidence that the application or the accepted external baseline already exists. The authoritative 29-table schema, `001_initial`, 282-test suite, and exact frozen lesson response must be recovered and verified before dependent implementation is accepted.

## Milestones

| Milestone | Due | Exit evidence |
| --- | --- | --- |
| M0 — Evidence and bootstrap | 2026-11-01 | Remote configured, both collaborators can open PRs, reproducible local/CI bootstrap exists, and missing baseline artifacts are recovered or explicitly remain `BLOCKED_EXTERNAL` |
| M1 — Frozen vertical slice | 2026-11-15 | Authoritative baseline verified; frozen lesson contract has executable tests; first content-to-training flow works without changing the contract |
| M2 — Parallel subsystems | 2026-12-06 | Content import/management and training state/listening/adaptive-review cores pass their track gates |
| M3 — Integrated UX | 2026-12-20 | Learner and teacher journeys work across tracks, including Arabic RTL, keyboard access, audio failures, and authorization checks |
| M4 — Demo-ready release | 2026-12-27 | Required checks pass, recovery is exercised, documentation is current, and both reviewers plus the joint review report no blockers |

## Weekly execution table

The IDs below are stable planning IDs. Keep them at the beginning of the GitHub issue title even after GitHub assigns an issue number.

| Week | Dates | Planned issues | Primary account | Required reviewer | Deliverable / acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| 1 | 2026-10-19–2026-10-25 | `S-001` Repository and GitHub bootstrap | `@xamad558-gif` | `@abouelkomsan10` | One new Понятно remote, collaborator access, labels/milestones, protected `main`, and a PR authored from each account |
| 1 | 2026-10-19–2026-10-25 | `S-002` Recover authoritative baseline artifacts | `@abouelkomsan10` | `@xamad558-gif` | Provenance recorded for schema, `001_initial`, 282 tests, and frozen lesson contract; absent items remain honestly blocked |
| 2 | 2026-10-26–2026-11-01 | `S-003` Reproducible service, database, and CI bootstrap | `@xamad558-gif` | `@abouelkomsan10` | Fresh setup starts FastAPI and PostgreSQL 16; CI runs documented checks; no Russian Life runtime dependency; no guessed schema or replacement initial migration is generated |
| 2 | 2026-10-26–2026-11-01 | `S-004` Security, privacy, and authorization baseline | `@abouelkomsan10` | `@xamad558-gif` | Data classification, recording retention/consent rules, role matrix, secret handling, and security test targets are documented |
| 3 | 2026-11-02–2026-11-08 | `S-005` Import and verify the accepted baseline | `@xamad558-gif` | `@abouelkomsan10` | Clean Alembic upgrade, exact invariant checks, baseline suite collection, and frozen OpenAPI/contract evidence |
| 3 | 2026-11-02–2026-11-08 | `C-101` Content source inventory and import mapping | `@xamad558-gif` | Content reviewer | Source-to-target mapping, stable-ID policy, locale fields, provenance/license, normalization, stress and `е/ё`, duplicates, and rejected rows with reasons are recorded |
| 3 | 2026-11-02–2026-11-08 | `T-201` Learning-state specification | `@abouelkomsan10` | Training reviewer | Attempt lifecycle, answer correction/immutability, progress formula, error taxonomy, retry/regrade, timestamps/timezone, idempotency, and concurrency rules are testable |
| 4 | 2026-11-09–2026-11-15 | `C-102` Frozen lesson content vertical slice | `@xamad558-gif` | Content reviewer | `GET /content/lessons/{id}` is implemented against the frozen contract with success/error/locale tests |
| 4 | 2026-11-09–2026-11-15 | `T-202` Attempt and progress vertical slice | `@abouelkomsan10` | Training reviewer | Starts only after `C-102` contract tests merge; a learner submits an attempt and reads progress without changing the lesson contract; integration tests pass |
| 5 | 2026-11-16–2026-11-22 | `C-103` Russian Life import dry-run | `@xamad558-gif` | Content reviewer | Deterministic dry-run report shows accepted/rejected/duplicate rows, provenance, and no application-shell or branding copy |
| 5 | 2026-11-16–2026-11-22 | `T-203` Listening and recording flow | `@abouelkomsan10` | Training reviewer | Informed consent, microphone denied/revoked, device/server boundary, storage/access, retention/deletion, interrupted upload, retry, playback, and recovery paths are tested |
| 6 | 2026-11-23–2026-11-29 | `C-104` Vocabulary, grammar, and exercise management | `@xamad558-gif` | Content reviewer | CRUD/publishing validation and multilingual content tests cover vocabulary, grammar, and exercises |
| 6 | 2026-11-23–2026-11-29 | `T-204` Attempts, progress, and errors | `@abouelkomsan10` | Training reviewer | Duplicate submissions are idempotent; progress and error aggregation are transactional and authorization-tested |
| 7 | 2026-11-30–2026-12-06 | `C-105` Multilingual content quality pass | `@xamad558-gif` | Content reviewer | Russian/Arabic display, mixed-direction text, fallback behavior, and content-data validators pass |
| 7 | 2026-11-30–2026-12-06 | `T-205` Deterministic adaptive review | `@abouelkomsan10` | Training reviewer | Approved grade mapping, interval/easiness bounds, first/late reviews, timezone boundaries, duplicates, concurrency, and clock-controlled tests produce explainable transitions |
| 8 | 2026-12-07–2026-12-13 | `C-106` Content administration workflow | `@xamad558-gif` | Content reviewer | Authorized editors can draft, validate, publish, and audit content; unauthorized actions are rejected |
| 8 | 2026-12-07–2026-12-13 | `T-206` Teacher workflow and analytics | `@abouelkomsan10` | Training reviewer | Student/teacher/group-owner/admin matrix blocks cross-group access to attempts, recordings, progress, assignments, and analytics; metrics are traceable |
| 9 | 2026-12-14–2026-12-20 | `S-006` Integrated learner and teacher UX | `@abouelkomsan10` | `@xamad558-gif` | Cross-track journeys pass Arabic RTL, keyboard, screen-reader, focus, audio-control, loading/empty/error, and responsive checks |
| 10 | 2026-12-21–2026-12-27 | `S-007` Release, recovery, and academic demo | `@abouelkomsan10` | `@xamad558-gif` | CI is green, migration/backup restore is exercised, release notes and demo script are complete, and both reviewers report no blockers |

## Dependency path

```text
S-001 ─┬─> S-003 ─> S-005 ─> C-102 ─┐
       └─> S-002 ─────────────> T-202 ├─> parallel track work ─> S-006 ─> S-007
S-004 ────────────────────────────────┘
```

- `S-002` may finish as a documented external block; `S-005`, `C-102`, and `T-202` may not claim completion until the authoritative artifacts are present.
- **M1 stop/go gate (2026-11-02):** if the authoritative schema, `001_initial`, 282-test suite, and exact lesson response are still absent, pause `S-005`, `C-102`, `T-202`, and every dependent issue. Record `BLOCKED_EXTERNAL`, reforecast milestone dates, and continue only independent work such as `C-101`, `T-201`, and approved documentation/security tasks. Never invent substitute artifacts to preserve the calendar.
- Content issues use `content/<issue-id>-<topic>`; training issues use `training/<issue-id>-<topic>`.
- Shared issues use `shared/<issue-id>-<topic>`, the primary account named above, both specialist reviews, and joint approval.
- A developer must not commit for the other developer or rewrite authorship. Pairing is recorded with Git trailers only when both people actually contributed.

## GitHub issue backlog

Create these issues in the order shown. Apply the milestone and labels exactly after the repository labels exist.

| ID | GitHub issue title | Labels | Milestone | Depends on |
| --- | --- | --- | --- | --- |
| S-001 | `[S-001] Bootstrap the Понятно repository and contribution controls` | `track:shared`, `priority:P1`, `type:infrastructure` | M0 | — |
| S-002 | `[S-002] Recover and record authoritative baseline artifacts` | `track:shared`, `priority:P1`, `type:evidence`, `status:blocked-external` | M0 | — |
| S-003 | `[S-003] Build reproducible FastAPI, PostgreSQL, and CI bootstrap` | `track:shared`, `priority:P1`, `type:infrastructure` | M0 | S-001 |
| S-004 | `[S-004] Define security, privacy, recording, and authorization baseline` | `track:shared`, `priority:P1`, `type:security` | M0 | S-001 |
| S-005 | `[S-005] Import and verify the accepted schema, migration, tests, and API baseline` | `track:shared`, `priority:P1`, `type:evidence` | M1 | S-002, S-003 |
| C-101 | `[C-101] Inventory Russian Life content sources and define import mapping` | `track:content`, `priority:P1`, `type:content` | M1 | S-001 |
| C-102 | `[C-102] Implement the frozen lesson content vertical slice` | `track:content`, `priority:P1`, `type:feature` | M1 | S-005 |
| C-103 | `[C-103] Implement deterministic Russian Life content import dry-run` | `track:content`, `priority:P1`, `type:content` | M2 | C-101, S-005 |
| C-104 | `[C-104] Implement vocabulary, grammar, and exercise management` | `track:content`, `priority:P1`, `type:feature` | M2 | C-102 |
| C-105 | `[C-105] Validate multilingual content and mixed-direction presentation` | `track:content`, `priority:P2`, `type:quality` | M2 | C-103, C-104 |
| C-106 | `[C-106] Implement authorized content administration workflow` | `track:content`, `priority:P1`, `type:feature` | M3 | C-104 |
| T-201 | `[T-201] Specify deterministic learning-state transitions` | `track:training`, `priority:P1`, `type:design` | M1 | S-001 |
| T-202 | `[T-202] Implement the attempt and progress vertical slice` | `track:training`, `priority:P1`, `type:feature` | M1 | S-005, T-201, C-102 |
| T-203 | `[T-203] Implement private listening and recording flow` | `track:training`, `priority:P1`, `type:feature` | M2 | S-004, S-005 |
| T-204 | `[T-204] Implement idempotent attempts, progress, and error tracking` | `track:training`, `priority:P1`, `type:feature` | M2 | T-201, T-202 |
| T-205 | `[T-205] Implement and verify the approved adaptive-review algorithm` | `track:training`, `priority:P1`, `type:feature` | M2 | T-201, T-204 |
| T-206 | `[T-206] Implement teacher groups, tests, assignments, and analytics` | `track:training`, `priority:P1`, `type:feature` | M3 | S-004, T-204 |
| S-006 | `[S-006] Verify integrated learner and teacher journeys` | `track:shared`, `priority:P1`, `type:quality` | M3 | C-105, C-106, T-203, T-205, T-206 |
| S-007 | `[S-007] Prepare verified release, recovery exercise, and academic demo` | `track:shared`, `priority:P1`, `type:release` | M4 | S-006 |

## Repository setup checklist

The repository administrator performs this once, then each developer works only from their own authenticated account.

1. Create a single repository for Понятно and add both `@xamad558-gif` and `@abouelkomsan10` with write access.
2. Add labels: `track:content`, `track:training`, `track:shared`, `priority:P1`, `priority:P2`, `type:feature`, `type:infrastructure`, `type:evidence`, `type:content`, `type:design`, `type:quality`, `type:security`, `type:release`, and `status:blocked-external`.
3. Create milestones M0 through M4 with the dates above.
4. Create the backlog issues and assign content issues to `@xamad558-gif`, training issues to `@abouelkomsan10`, and shared issues only to the single primary account in the weekly table; the other account is a reviewer, not a second implementation owner.
5. Protect `main`: require pull requests, required CI checks, resolved conversations, and no direct pushes. Configure CODEOWNERS or required reviewers after the repository ownership model is confirmed.
6. Each account opens one small bootstrap PR to prove authentication, commit attribution, branch naming, and review routing.
7. Never upload the legacy Russian Life application or credentials. Only normalized, validated, attributable learning data may enter through a content-track pull request.

## Weekly operating rhythm

| When | Action | Evidence |
| --- | --- | --- |
| Monday | Confirm issue scope, owner, dependency status, and acceptance checks | Updated issue description and branch link |
| Wednesday | Track reviewer checks evidence and boundary drift | Review comment citing files/tests |
| Friday | Open or update PR; run relevant quality gates | PR checklist, commands, results, and known gaps |
| Before merge | Specialist reviewer(s), then joint review | No unresolved blocking findings |
| After merge | Update traceability and milestone status | Linked PR and reproducible evidence |

