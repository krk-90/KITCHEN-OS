# KitchenOS Database — v0.1

## Source of truth

Supabase PostgreSQL is the transactional source of truth. Supabase Auth owns credentials and sessions. Application profiles contain display information only and are not an authorization source.

## Schema snapshot

The reviewable schema snapshot is `supabase/schema.sql`. It defines:

- Profiles, households, memberships and invitations.
- Ingredient categories, units, ingredients and aliases.
- A small manually curated starter catalogue in `supabase/seed.sql`.
- Packaged products and barcode metadata.
- Storage locations and household low-stock settings.
- Inventory batches and append-only inventory movements.
- Household creation, invitation lifecycle and inventory mutation RPCs.
- Household membership helper functions, RLS policies and dashboard views.

**Important:** `supabase/schema.sql` is a schema snapshot for review. It is not yet a timestamped migration and has not been applied to the connected Supabase project. Do not run it against production as an ad-hoc SQL script.

## Data integrity

- UUID primary keys and foreign keys establish identity and relationships.
- Quantities use PostgreSQL `NUMERIC`; never use floating-point storage for stock.
- A batch references exactly one ingredient or packaged product.
- A batch's storage location must belong to the same household.
- Expiry status and expiry date must be consistent.
- Every batch begins with an opening movement.
- Consume, waste and adjustment operations update batch balance and append movement history in one transaction.
- Idempotency keys prevent duplicate stock mutations.
- Movement updates/deletes are not granted to normal application roles.
- Low-stock quantity is normalized to a common base unit before comparison.
- Expiry is evaluated using the household timezone.

## Tenant isolation

Every household-owned table carries `household_id`. RLS is enabled on all exposed application tables. Membership helper functions live in the non-exposed `private` schema to avoid recursive membership policies. API requests use the user's bearer JWT, not the service-role key.

## Migration workflow

1. Install and inspect the Supabase CLI version.
2. Run `supabase migration new kitchenos_v01_core` to generate the timestamped migration filename.
3. Review and copy the approved SQL from `supabase/schema.sql` into that generated migration.
4. Apply to a local development database first.
5. Run schema, RLS, transaction and idempotency tests.
6. Apply to a separate staging project.
7. Run Supabase security/performance checks and verify rollback/restore procedures.
8. Only then schedule production migration.

See [Supabase migration instructions](../supabase/README.md).
