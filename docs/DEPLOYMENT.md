# KitchenOS Deployment — v0.1

## Environments

Maintain separate local, staging and production Supabase projects. Do not test schema changes against production first.

## Backend environment

The current FastAPI backend reads these settings from the repository-root `.env` file:

```dotenv
supabase_url=https://<project-ref>.supabase.co
supabase_public_anon_key=<publishable-or-legacy-anon-key>
supabase_service_role_key=<server-only-secret>
```

The service-role key is required only for trusted server-side product-cache writes. It must never be placed in a frontend environment variable or committed to Git.

## Run locally

```bash
python -m pip install -r requirements-lock.txt
python -m app.main
```

API docs: `http://127.0.0.1:8000/docs`  
Liveness: `http://127.0.0.1:8000/health/live`

## Database release

Use the migration workflow in [DATABASE.md](DATABASE.md). Apply to local first, then staging. Validate RLS and transactional behavior before production. Use expand/contract migrations for future schema changes.

## CI

GitHub Actions installs `requirements-lock.txt`, runs pytest, then applies the schema and seed to an ephemeral PostgreSQL 17 database and runs database invariant checks on pushes to `main` and `feat/**` and on pull requests targeting `main`.

## Production readiness still pending

- Active staging/production Supabase projects and verified secrets.
- Migration replay and database integration tests.
- Container build and deployment workflow.
- HTTPS ingress, rate limiting and trusted proxy configuration.
- Structured request logging, error tracking and alerts.
- Database backup configuration and restore drill.
- Rollback runbooks and documented RPO/RTO.
- Load/performance tests for household inventory and catalogue search.

Do not describe the current branch as production-ready until these checks are completed.
