# Supabase project workflow

## Current status

The connected Supabase project was found in an inactive/paused state during repository work. The schema has therefore been prepared as `schema.sql` for review only; no remote database changes have been executed.

## Create a proper migration

Use the Supabase CLI to generate the migration filename; do not invent a timestamp:

```bash
supabase --version
supabase migration --help
supabase migration new kitchenos_v01_core
```

Copy the reviewed contents of `schema.sql` into the generated timestamped file under `supabase/migrations/`. After the migration has been applied locally, run `supabase/seed.sql` against the local development database to load the starter ingredient catalogue. Seed inserts are idempotent.

## Local validation

Inspect available CLI commands before using them:

```bash
supabase --help
supabase start
supabase db reset
supabase migration list
```

Run the test suite and review RLS behavior using separate test users/households. Never use a production service-role key in local tests.

## Remote rollout

1. Confirm the intended Supabase project and environment.
2. Restore/activate the project if needed.
3. Verify the migration list and schema state before applying anything.
4. Apply the reviewed migration to staging.
5. Run integration tests and Supabase security/performance checks.
6. Obtain explicit release approval before production changes.

Do not paste secrets into GitHub files or commit `.env`.
