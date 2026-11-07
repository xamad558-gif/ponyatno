# Project context

## Product idea

«Понятно» helps foreign students learn Russian through a connected multilingual curriculum: vocabulary and grammar content feed exercises, listening and speaking practice, progress tracking, error analysis, adaptive review, and teacher-guided assignments.

The initial interface languages are Arabic, English, and French. Arabic is RTL; English and French are LTR. Russian is the language being learned in the current project. Teaching a foreign language to a Russian-speaking learner is a future possibility and is outside the current scope; see `adr/0002-interface-locales-and-learning-direction.md`.

The name is a Russian word learners hear and use at the moment of understanding. It keeps the product centered on learning Russian rather than on an English-language brand.

## System shape

The application is a modular monolith unless a later approved architecture decision says otherwise. Functional modules share one PostgreSQL database while keeping clear service and ownership boundaries.

```text
Clients
  -> FastAPI application
       -> Content and language-learning module
       -> Training and listening module
       -> Progress and adaptive-review module
       -> Teacher and analytics module
       -> Shared identity/infrastructure
  -> SQLAlchemy 2.x
  -> PostgreSQL 16
```

Pydantic models will define request and response boundaries. Alembic will own schema changes. Automated tests protect the 31-table baseline; the frozen lesson endpoint gains contract tests when it is implemented. Remaining gaps are tracked in `REQUIREMENTS_TRACEABILITY.md`.

## Data domains

- Identity and access: students, teachers, roles, and group membership.
- Curriculum: levels, topics, lessons, vocabulary, verbs, pronouns, grammar, and multilingual explanations.
- Assessment: exercises, questions/items, attempts, and answers.
- Learning state: progress, observed errors, review scheduling, and SM-2 state.
- Audio learning: dialogues, mini-podcasts, listening activities, shadowing, and recordings.
- Teaching: groups, tests, assignments, dashboards, and analytics.

The authoritative table names, columns, relations, and constraints are the accepted schema and Alembic migration. This overview describes domains; it does not authorize schema changes.

## Relationship to Russian Life

Russian Life / Russian Daily Life remains an independent legacy project. Its vocabulary and educational material can enter Понятно only through an explicit import/curation task owned by the content track. Application code, repository history, release identity, and runtime dependencies stay separate.

