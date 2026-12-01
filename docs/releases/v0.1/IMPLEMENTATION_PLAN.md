# KitchenOS v0.1 — Implementation Plan and Tickets

## 1. Delivery sequence

Build in vertical slices. Each slice must include API validation, authorization, persistence, tests and a usable UI path before moving to the next.

1. Resolve backend framework and auth policy decisions.
2. Repository foundation, local environment and CI.
3. Supabase migrations, profiles, households, memberships and RLS.
4. Ingredient catalogue, units and search.
5. Barcode lookup adapter and product cache.
6. Household storage locations.
7. Inventory batches and opening movements.
8. Consume, waste and adjustment transactions.
9. Low-stock and expiry dashboard.
10. End-to-end, security, operational and release verification.

## 2. Implementation tickets

GitHub tracking issues: [KOS-01 #2](https://github.com/krk-90/KITCHEN-OS/issues/2), [KOS-02 #3](https://github.com/krk-90/KITCHEN-OS/issues/3), [KOS-03 #4](https://github.com/krk-90/KITCHEN-OS/issues/4), [KOS-04 #5](https://github.com/krk-90/KITCHEN-OS/issues/5), [KOS-05 #6](https://github.com/krk-90/KITCHEN-OS/issues/6), [KOS-06 #7](https://github.com/krk-90/KITCHEN-OS/issues/7), [KOS-07 #8](https://github.com/krk-90/KITCHEN-OS/issues/8), [KOS-08 #9](https://github.com/krk-90/KITCHEN-OS/issues/9), [KOS-09 #10](https://github.com/krk-90/KITCHEN-OS/issues/10), [KOS-10 #11](https://github.com/krk-90/KITCHEN-OS/issues/11), [KOS-11 #12](https://github.com/krk-90/KITCHEN-OS/issues/12), [KOS-12 #13](https://github.com/krk-90/KITCHEN-OS/issues/13).

### KOS-01 — Resolve architecture and authentication decisions
**Priority:** P0 | **Depends on:** none
- Resolve README Node.js/TypeScript versus architecture FastAPI/Python mismatch.
- Confirm Supabase Auth email-verification behavior.
- Document API authentication, user identity propagation and database access strategy.
- Pin supported runtime/dependency versions and update architecture docs.

**Done when:** one backend stack and one Auth policy are recorded consistently in README and architecture docs; no application code relies on conflicting assumptions.

### KOS-02 — Establish backend foundation and test harness
**Priority:** P0 | **Depends on:** KOS-01
- Create backend application skeleton and modular boundaries.
- Add environment configuration and startup validation.
- Add request validation, error response convention and request correlation IDs.
- Add unit/integration test harness and local developer instructions.
- Add liveness/readiness endpoints.

**Done when:** backend starts locally, invalid configuration fails clearly, health endpoints work and CI can run tests.

### KOS-03 — Create Supabase schema and migration workflow
**Priority:** P0 | **Depends on:** KOS-01
- Initialize Supabase migration and seed structure.
- Create profiles, households, household_members and invitations.
- Create catalogue, units and alias tables.
- Add constraints, indexes and updated_at handling.
- Seed base units and initial categories.

**Done when:** a clean local database can be migrated and seeded reproducibly; migration status is clean.

### KOS-04 — Implement authentication and household onboarding
**Priority:** P0 | **Depends on:** KOS-02, KOS-03
- Integrate Supabase Auth in clients and backend.
- Create/read profile.
- Create household and owner membership atomically.
- Create default storage locations during onboarding.
- Support household listing and active household selection.

**Done when:** a new user can register, sign in, create a household and see only their memberships.

### KOS-05 — Implement household invitations and RLS
**Priority:** P0 | **Depends on:** KOS-03, KOS-04
- Create hashed, expiring invitation tokens.
- Invite by email, accept, revoke and remove member.
- Enforce owner/member permissions.
- Enable RLS on all exposed application tables.
- Add cross-household authorization tests.

**Done when:** invited member can join; expired/revoked/used invitations fail; unrelated users cannot read or mutate household records.

### KOS-06 — Build ingredient catalogue and search
**Priority:** P0 | **Depends on:** KOS-03
- Add curated ingredient seed dataset, categories and aliases.
- Implement normalized search by canonical name and alias.
- Add pagination and active/inactive filtering.
- Expose supported unit and category in results.
- Define no-match behavior without silently creating global records.

**Done when:** common seeded ingredients are searchable, aliases resolve to one canonical ingredient, and search is bounded and tested.

### KOS-07 — Implement barcode product lookup
**Priority:** P1 | **Depends on:** KOS-02, KOS-03
- Build a provider adapter for Open Food Facts.
- Validate barcode input and normalize provider response.
- Cache products by barcode with provider provenance and fetched_at.
- Handle not-found, timeout, rate-limit and incomplete response.
- Add manual fallback and provider attribution.

**Done when:** a supported barcode returns normalized product data; lookup does not create inventory; provider failure does not block manual entry.

### KOS-08 — Implement household storage locations
**Priority:** P0 | **Depends on:** KOS-04
- Seed Pantry, Refrigerator and Freezer.
- List, create, rename, reorder and archive locations.
- Prevent archiving/deleting locations with active stock.
- Enforce household membership and location ownership.

**Done when:** members can manage locations and cross-household location references are rejected.

### KOS-09 — Implement inventory batches and opening movements
**Priority:** P0 | **Depends on:** KOS-05, KOS-06, KOS-07, KOS-08
- Add inventory batch create/list/detail/update metadata.
- Support ingredient or packaged product stock subject.
- Validate quantity/unit dimension, location and expiry state.
- Create opening movement atomically.
- Display batch list and aggregated inventory totals.

**Done when:** adding stock creates exactly one batch and opening movement; batches remain separate; invalid units and locations are rejected.

### KOS-10 — Implement consume, waste and adjustment operations
**Priority:** P0 | **Depends on:** KOS-09
- Add consume and waste commands.
- Add stock adjustment with required reason.
- Implement atomic balance update plus immutable movement insert.
- Enforce non-negative balance and idempotency.
- Handle concurrent updates safely.
- Display movement history.

**Done when:** balance reconciles with movement ledger; retries do not duplicate operations; over-consumption fails without partial writes.

### KOS-11 — Implement low-stock and expiry dashboard
**Priority:** P1 | **Depends on:** KOS-09, KOS-10
- Add per-household ingredient low-stock thresholds.
- Calculate usable stock excluding expired batches.
- Classify expiry using household timezone.
- Display expired, today, soon, good and unknown/not-applicable groups.
- Link dashboard alerts to contributing batches.

**Done when:** dashboard values reconcile with inventory; timezone boundary and low-stock threshold tests pass.

### KOS-12 — Complete v0.1 end-to-end and security verification
**Priority:** P0 | **Depends on:** KOS-04 through KOS-11
- Add onboarding, invitation, add-stock, barcode, consume, waste, adjust and dashboard E2E tests.
- Verify RLS and API authorization for owner/member/unrelated user.
- Test idempotency, concurrency, migration replay and failure recovery.
- Review logs, health checks, secrets and dependency vulnerabilities.
- Update setup, API and operations documentation.

**Done when:** all v0.1 acceptance criteria pass; no critical/high security findings remain; known limitations are documented.

## 3. Test matrix

| Area | Required tests |
|---|---|
| Auth | Valid/invalid credentials, expired session, protected endpoint |
| Household | Owner creation, membership, invitation expiry/revocation, member removal |
| RLS | Owner/member access, unrelated household denial, unauthenticated denial |
| Catalogue | Canonical search, alias search, inactive item, empty query, pagination |
| Barcode | Valid, unknown, malformed, timeout, rate limit, incomplete provider payload |
| Locations | Default creation, rename, archive with/without stock, cross-household ID |
| Inventory | Positive decimal quantity, zero/negative, incompatible unit, expiry states, batch separation |
| Movements | Opening, consume, waste, adjustment, immutable history, idempotent retry |
| Concurrency | Two consumes against same balance, adjustment racing with consume |
| Dashboard | Expired exclusion, today/soon boundaries, household timezone, low-stock threshold |
| Regression | Failed transaction leaves neither partial balance nor partial movement |

## 4. Definition of Done

A ticket is complete only when:
- Requirements and edge cases are implemented.
- API validation and authorization are enforced server-side.
- Database constraints/RLS cover relevant invariants.
- Unit and integration tests pass.
- User-facing behavior is verified.
- Logs and safe error handling exist.
- Documentation is updated.
- No unrelated features or speculative infrastructure are added.

## 5. Release exit criteria

- All P0 tickets closed.
- P1 barcode and dashboard tickets closed or explicitly deferred by product decision.
- CI passes on the release branch.
- Migration applies to a clean database.
- RLS and cross-household tests pass.
- Inventory movement reconciliation and idempotency tests pass.
- Core journeys pass on supported mobile and desktop viewports.
- Security review completed and high/critical findings resolved.
- Deployment and rollback instructions are ready.
