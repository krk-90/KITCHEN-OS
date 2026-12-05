# KitchenOS Testing Strategy — v0.1

## Local test commands

```bash
python -m pip install -r requirements-lock.txt
pytest -q
```

## Current automated coverage

`tests/test_auth_endpoints.py` and `tests/test_supabase_auth.py` cover existing authentication behavior.

`tests/test_kitchen_endpoints.py` covers API contract behavior for:
- Liveness endpoint.
- Household creation RPC request.
- Household-scoped location creation.
- Decimal-safe inventory request payload.
- Negative consumption ledger delta.
- Signed adjustment payload.
- Invitation token hashing.
- Invalid barcode rejection.
- Empty ingredient search.

## PostgreSQL CI smoke coverage

The GitHub Actions workflow starts an ephemeral PostgreSQL 17 service, creates a minimal Supabase Auth compatibility schema, applies `supabase/schema.sql` and `supabase/seed.sql`, then exercises household creation, default locations, owner membership, inventory batch/movement idempotency, overdraw rejection, invitation acceptance, last-owner protection, low-stock/expiry calculations and unrelated-household RLS isolation.

## Additional database integration tests before v0.1 release

- Fresh schema setup and migration replay.
- RLS: anonymous denial; owner/member access; unrelated household denial.
- Household creation creates exactly one owner and three default locations atomically.
- Invitation email mismatch, expiry, reuse and revocation.
- Last-owner removal prevention.
- Batch subject XOR and expiry constraints.
- Unit dimension mismatch rejection.
- Negative balance rejection under concurrent consume requests.
- Duplicate idempotency-key replay returns the original operation without a second movement.
- Adjustment reason enforcement and movement immutability.
- Location archive is blocked while active stock remains.
- Expiry date boundary tests in multiple household timezones.
- Low-stock aggregation across compatible units and exclusion of expired stock.

## Quality gates

A green endpoint unit-test suite is not proof of database correctness. Database integration and cross-household RLS tests are release blockers. End-to-end UI tests remain pending until a web/mobile client exists.
