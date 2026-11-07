# Engineering quality gates

These gates scale with project maturity. A gate becomes enforceable as soon as the corresponding executable artifact exists; missing artifacts remain visible gaps rather than silently passing.

## Gate 0 — Scope and ownership

- Requirement is linked in `REQUIREMENTS_TRACEABILITY.md`.
- Primary functional owner is named.
- Branch prefix matches `content/`, `training/`, or approved `shared/` work.
- Russian Life is used only as an explicit content reference, never as a runtime dependency.

## Gate 1 — Architecture and contracts

- Change stays inside the modular-monolith boundaries.
- Frozen schema, migration, and API contracts are unchanged unless an ADR and both-track review approve the change.
- Public API changes define validation, authorization, response/error behavior, and compatibility.
- Important invariants are enforced in the database when practical.
- Migrations are forward-safe, reviewed, and have recovery notes.

## Gate 2 — Correctness and tests

- Deterministic business rules remain deterministic.
- Happy path, failure path, invalid input, authorization, empty data, and boundary conditions are covered as applicable.
- Concurrent or retryable operations consider idempotency and duplicate effects.
- Test reports list `RAN`, `PASSED`, `FAILED`, and `NOT RUN`.
- Tests or checks are never deleted, disabled, or weakened merely to obtain green status.

## Gate 3 — Security and data

- Authentication and authorization are enforced server-side.
- Inputs are validated and outputs do not expose internals or secrets.
- Student recordings, progress, teacher data, and analytics have explicit access and retention behavior.
- Secrets are not committed, bundled, logged, or documented.
- Rate limits and abuse controls exist for exposed/high-cost operations when applicable.

## Gate 4 — User experience

- Loading, empty, success, validation, offline/network, permission-denied, and server-error states exist where relevant.
- Keyboard navigation, focus, labels, contrast, scaling, reduced motion, and accessible errors are checked.
- Locale formatting and Arabic RTL/mixed-direction rules follow `USER_EXPERIENCE_STANDARD.md`.
- Audio and recording interactions expose status, permission, retry, and privacy feedback.

## Gate 5 — Operations

- Configuration is environment-based and validated at startup.
- Logs are structured and correlate requests without leaking sensitive data.
- Health/readiness behavior is defined.
- Deployment and schema changes are repeatable and rollback-aware.
- Backup strategy is not called complete until restore is tested.

## Pull-request evidence

Every material PR must report:

```text
RAN:
- <command/check>

PASSED:
- <verified result>

FAILED:
- <failure and impact>

NOT RUN:
- <check and reason>
```

## Production-readiness rule

“Production ready” requires evidence across product journeys, security, data/migrations, tests, deployment, observability, rollback, and recovery. Documentation alone never satisfies an executable gate.

