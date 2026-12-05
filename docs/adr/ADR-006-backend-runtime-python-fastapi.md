# ADR-006: Use Python and FastAPI for the v0.1 backend

- **Status:** Accepted for v0.1
- **Date:** 2026-12-05
- **Decision owners:** KitchenOS maintainers

## Context

The initial README proposed a TypeScript API, while the repository already contains a working Python/FastAPI application, Supabase Auth integration, requirements and authentication tests. The v0.1 PRD identified this as an unresolved runtime mismatch.

## Decision

Use **Python + FastAPI + Pydantic** for the v0.1 backend. Keep the web and mobile clients as separate planned TypeScript applications. Supabase PostgreSQL remains the source of truth, and the FastAPI API uses the authenticated user's JWT for household data operations.

## Consequences

- Preserve the existing authentication implementation and test suite.
- Backend validation and API contracts use Pydantic and FastAPI OpenAPI.
- Add dependencies only when required by a feature.
- Do not introduce a parallel TypeScript API during v0.1.
- Update README and architecture documentation to reflect actual implementation.
- Revisit this decision only through a new ADR backed by a concrete operational or team need.
