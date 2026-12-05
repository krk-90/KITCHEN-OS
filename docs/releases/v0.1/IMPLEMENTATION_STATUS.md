# KitchenOS v0.1 implementation status

> Branch: `feat/database-foundation`  
> Status: Implementation in progress; not release-ready.

## Added on this branch

- Supabase schema review snapshot with household, catalogue, product, location, settings, batch and movement tables.
- Idempotent curated starter ingredient/alias seed.
- RLS policies and membership helper functions.
- Transactional RPCs for household creation and inventory batch/movement changes.
- Invitation create/accept/revoke and member-removal RPCs.
- Household-local expiry view and normalized low-stock view.
- FastAPI routes for household, membership, invitations, catalogue search, barcode lookup, locations, inventory, stock movements, thresholds and dashboard data.
- Pytest endpoint contract tests (21 passed in GitHub Actions on the latest API-only run).
- PostgreSQL 17 CI job that applies the schema/seed and exercises household creation, RLS isolation, inventory idempotency, overdraw protection, invitations, expiry and low-stock calculations (verification run pending).
- API, database, security, testing and deployment documentation.
- ADR resolving the Python/TypeScript backend runtime mismatch.

## Not yet verified

- SQL has not been applied to a Supabase database.
- The connected Supabase project was inactive when inspected.
- No timestamped Supabase migration has been generated.
- RLS policies, RPCs, constraints and dashboard views passed the current PostgreSQL 17 CI smoke suite; full concurrency and role-matrix tests remain outstanding.
- The latest GitHub Actions run passed all 21 API tests and the PostgreSQL 17 schema/seed smoke suite.
- Open Food Facts live lookup and product caching have not been integration-tested.
- Email delivery is not configured; invitations currently return a one-time token for manual sharing.
- Per-inventory-item provider-data correction and a dedicated manual product-creation flow remain unimplemented.
- Responsive web/mobile clients are not present in this repository; no UI workflow has been implemented yet.
- No production deployment, backup/restore drill or load test has been performed.

## Release blockers

1. Restore/activate the intended Supabase project with owner approval.
2. Generate a timestamped migration using the Supabase CLI.
3. Apply to a local/staging database and resolve SQL errors.
4. Add and pass database/RLS/inventory concurrency tests.
5. Run CI and fix all failures.
6. Review security and performance findings.
7. Implement or explicitly defer client UI and email delivery in the release plan.
