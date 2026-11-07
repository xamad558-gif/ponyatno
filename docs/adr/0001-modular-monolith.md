# ADR 0001: Start as a modular monolith

- Status: Accepted
- Date: 2026-10-14
- Decision owners: Both academic tracks, governed by joint review

## Context

Понятно has two academic development tracks that share identity, curriculum contracts, student progress, and one PostgreSQL database. The team is small, the application implementation is not yet committed, and there is no evidence of independent scaling or deployment requirements.

## Options considered

1. One unstructured application package.
2. A modular monolith with explicit functional modules and shared contracts.
3. Separate microservices per academic track.

## Decision

Use a FastAPI modular monolith backed by PostgreSQL 16. Organize modules by functional ownership, not frontend/backend layers. Keep shared identity, configuration, database session management, and cross-track contracts explicit.

## Rationale

This gives the two developers clear boundaries while keeping local development, transactions, migrations, testing, and deployment proportionate to the current project. It avoids premature distributed-system cost without preventing later extraction.

## Consequences

- Both tracks share one deployable application and migration history.
- Cross-module calls use explicit service/contracts rather than importing internal persistence details.
- Shared changes require both-track review.
- Module boundaries must be tested because process isolation does not enforce them.

## Reversibility

A module may be extracted later when measured needs justify independent scaling, security isolation, different compute/runtime requirements, or independent deployment. Extraction requires a new ADR and a migration/rollback plan.

