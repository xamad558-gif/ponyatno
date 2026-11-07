# Понятно

«Понятно» is a multilingual web platform for foreign students learning Russian.

Academic title:

> «Понятно» — многоязычная веб-платформа для изучения русского языка иностранными студентами

This repository is a new project. Russian Life / Russian Daily Life is a legacy prototype and a source of vocabulary and learning material only; it is not the application foundation and must not be mixed into this codebase.

## Current status

The repository holds the database layer: 31 tables, migrations `001`–`003`, and their tests. The HTTP application, services, and web client are being built part by part. Run instructions are in [server/README.md](server/README.md).

Do not describe the application as implemented or production-ready until the evidence gates in [docs/QUALITY_GATES.md](docs/QUALITY_GATES.md) are satisfied. The current evidence and gaps are recorded in [docs/REQUIREMENTS_TRACEABILITY.md](docs/REQUIREMENTS_TRACEABILITY.md).

## Accepted architecture contract

- FastAPI and Pydantic
- SQLAlchemy 2.x
- PostgreSQL 16
- Alembic migrations
- Baseline: 31 database tables, migrations `001_initial` → `002_search_lang_integrity` → `003_images`
- Frozen public contract: `GET /content/lessons/{id}`

The accepted database and API contracts may change only through a documented cross-track decision. Their exact artifacts must be committed before implementation work can claim conformance.

## Development tracks

- `@xamad558-gif`: multilingual content, vocabulary, grammar, exercises, and content management.
- `@abouelkomsan10`: listening, practice, attempts, progress, adaptive review, teacher workflows, and analytics.

Both developers contribute through their own GitHub accounts to one repository. See [docs/OWNERSHIP.md](docs/OWNERSHIP.md) for branch and review boundaries.

## Engineering workflow

- [CONTRIBUTING.md](CONTRIBUTING.md): branch, review, evidence, and handoff workflow.
- [docs/BUILD_SCHEDULE.md](docs/BUILD_SCHEDULE.md): dated build plan, GitHub backlog, assignments, and milestones.
- [docs/architecture/ER_UML_REPORT.md](docs/architecture/ER_UML_REPORT.md): conceptual/logical database ERDs and UML behavior for the graduation report.
- [docs/QUALITY_GATES.md](docs/QUALITY_GATES.md): quality gates and definition of done.
- [docs/USER_EXPERIENCE_STANDARD.md](docs/USER_EXPERIENCE_STANDARD.md): multilingual, accessibility, Arabic RTL, and learning-flow standards.
- [docs/adr/0001-modular-monolith.md](docs/adr/0001-modular-monolith.md): architecture decision record.

