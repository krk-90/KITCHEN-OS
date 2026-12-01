# KitchenOS v0.1 — Database Design

> Database: Supabase PostgreSQL
> Design: normalized transactional schema (3NF-oriented)
> Scope: authentication linkage, households, catalogue, locations, inventory and stock movements

## 1. Design principles

- Supabase Auth owns credentials and sessions. Do not duplicate passwords or auth tokens in application tables.
- PostgreSQL is the source of truth for household membership, inventory balances and movement history.
- Global catalogue data is distinct from household-owned inventory.
- Every household-owned row carries household_id directly or is reached through a household-scoped parent.
- Quantities use NUMERIC, never FLOAT/REAL/DOUBLE PRECISION.
- Inventory balance changes and movement inserts are one atomic transaction.
- RLS is enabled on every exposed application table.
- Migrations are the only source-controlled schema change mechanism.

## 2. Entity relationship overview

```mermaid
erDiagram
  AUTH_USERS ||--o| PROFILES : has
  AUTH_USERS ||--o{ HOUSEHOLD_MEMBERS : joins
  HOUSEHOLDS ||--o{ HOUSEHOLD_MEMBERS : contains
  HOUSEHOLDS ||--o{ HOUSEHOLD_INVITATIONS : issues
  HOUSEHOLDS ||--o{ STORAGE_LOCATIONS : owns
  HOUSEHOLDS ||--o{ INVENTORY_ITEMS : owns
  HOUSEHOLDS ||--o{ HOUSEHOLD_INGREDIENT_SETTINGS : configures
  INGREDIENT_CATEGORIES ||--o{ INGREDIENTS : groups
  INGREDIENTS ||--o{ INGREDIENT_ALIASES : has
  INGREDIENTS ||--o{ HOUSEHOLD_INGREDIENT_SETTINGS : configures
  INGREDIENTS ||--o{ INVENTORY_ITEMS : stocked_as
  PRODUCTS ||--o{ INVENTORY_ITEMS : stocked_as
  STORAGE_LOCATIONS ||--o{ INVENTORY_ITEMS : stores
  INVENTORY_ITEMS ||--o{ INVENTORY_MOVEMENTS : records
  AUTH_USERS ||--o{ INVENTORY_ITEMS : created
  AUTH_USERS ||--o{ INVENTORY_MOVEMENTS : performs
```

## 3. Tables

### 3.1 Supabase Auth and profiles

**auth.users** — managed by Supabase Auth. Referenced by UUID; do not write directly to this table.

**public.profiles**
- id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE
- display_name TEXT
- avatar_url TEXT NULL
- created_at TIMESTAMPTZ NOT NULL DEFAULT now()
- updated_at TIMESTAMPTZ NOT NULL DEFAULT now()

Profile data is not an authorization source. Never use user-editable user_metadata for roles or access decisions.

### 3.2 Households and membership

**public.households**
- id UUID PRIMARY KEY DEFAULT gen_random_uuid()
- name TEXT NOT NULL, CHECK length(trim(name)) BETWEEN 1 AND 80
- timezone TEXT NOT NULL DEFAULT 'Asia/Kolkata'
- locale TEXT NOT NULL DEFAULT 'en-IN'
- currency_code CHAR(3) NOT NULL DEFAULT 'INR'
- created_by UUID NOT NULL REFERENCES auth.users(id)
- created_at, updated_at TIMESTAMPTZ NOT NULL DEFAULT now()

Timezone, locale and currency are household preferences; the defaults are India-first fallbacks and must be editable during onboarding.

**public.household_members**
- id UUID PRIMARY KEY DEFAULT gen_random_uuid()
- household_id UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE
- user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE
- role TEXT NOT NULL CHECK role IN ('owner','member')
- joined_at TIMESTAMPTZ NOT NULL DEFAULT now()
- UNIQUE (household_id, user_id)
- UNIQUE (id, household_id)

Invariant: a household must always have one active owner. Enforce owner creation atomically with household creation; do not permit deletion/demotion of the last owner.

**public.household_invitations**
- id UUID PRIMARY KEY DEFAULT gen_random_uuid()
- household_id UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE
- email TEXT NOT NULL (store normalized lowercase address)
- role TEXT NOT NULL DEFAULT 'member' CHECK role = 'member'
- token_hash TEXT NOT NULL UNIQUE
- invited_by UUID NOT NULL REFERENCES auth.users(id)
- expires_at TIMESTAMPTZ NOT NULL
- accepted_at TIMESTAMPTZ NULL
- revoked_at TIMESTAMPTZ NULL
- created_at TIMESTAMPTZ NOT NULL DEFAULT now()

Never store the raw invitation token. Acceptance must verify the authenticated email, token hash, expiry and unused/revoked state in one transaction.

### 3.3 Global ingredient catalogue

**public.ingredient_categories**
- id UUID PRIMARY KEY DEFAULT gen_random_uuid()
- name TEXT NOT NULL UNIQUE
- slug TEXT NOT NULL UNIQUE

**public.units**
- id UUID PRIMARY KEY DEFAULT gen_random_uuid()
- code TEXT NOT NULL UNIQUE (examples: g, kg, ml, l, each)
- name TEXT NOT NULL
- dimension TEXT NOT NULL CHECK dimension IN ('mass','volume','count')
- to_base_factor NUMERIC(18,8) NOT NULL CHECK to_base_factor > 0
- is_active BOOLEAN NOT NULL DEFAULT true

Base units: g for mass, ml for volume and each for count. Conversion is allowed only within a dimension using explicit factors. No mass-volume conversion is provided without an ingredient-specific density model (deferred).

**public.ingredients**
- id UUID PRIMARY KEY DEFAULT gen_random_uuid()
- category_id UUID NULL REFERENCES ingredient_categories(id)
- canonical_name TEXT NOT NULL
- default_unit_id UUID NOT NULL REFERENCES units(id)
- is_active BOOLEAN NOT NULL DEFAULT true
- source_name TEXT NULL
- source_record_id TEXT NULL
- created_at, updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
- UNIQUE (canonical_name) for the initial curated catalogue

**public.ingredient_aliases**
- id UUID PRIMARY KEY DEFAULT gen_random_uuid()
- ingredient_id UUID NOT NULL REFERENCES ingredients(id) ON DELETE CASCADE
- alias TEXT NOT NULL
- normalized_alias TEXT NOT NULL
- locale TEXT NOT NULL DEFAULT 'en'
- UNIQUE (locale, normalized_alias)

Aliases support spelling and regional-language search; they do not create separate ingredient identities.

### 3.4 Packaged product catalogue

**public.products**
- id UUID PRIMARY KEY DEFAULT gen_random_uuid()
- barcode TEXT NOT NULL UNIQUE
- product_name TEXT NOT NULL
- brand TEXT NULL
- net_quantity NUMERIC(14,3) NULL CHECK net_quantity > 0
- net_unit_id UUID NULL REFERENCES units(id)
- image_url TEXT NULL
- ingredients_text TEXT NULL
- allergens_text TEXT NULL
- provider TEXT NOT NULL
- provider_product_id TEXT NULL
- source_updated_at TIMESTAMPTZ NULL
- fetched_at TIMESTAMPTZ NOT NULL DEFAULT now()
- data_quality_status TEXT NOT NULL DEFAULT 'unreviewed'
- provider_payload JSONB NULL
- created_at, updated_at TIMESTAMPTZ NOT NULL DEFAULT now()

The provider payload is cached for traceability, not used as trusted business data. Validate URL schemes and payload size. Provider data must retain attribution and comply with its license/terms. A product lookup does not create stock.

### 3.5 Household storage locations

**public.storage_locations**
- id UUID PRIMARY KEY DEFAULT gen_random_uuid()
- household_id UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE
- name TEXT NOT NULL
- location_type TEXT NOT NULL CHECK location_type IN ('pantry','refrigerator','freezer','other')
- sort_order INTEGER NOT NULL DEFAULT 0
- archived_at TIMESTAMPTZ NULL
- created_by UUID NOT NULL REFERENCES auth.users(id)
- created_at, updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
- UNIQUE (id, household_id)

Create Pantry, Refrigerator and Freezer in the household onboarding transaction. Enforce case-insensitive active-name uniqueness per household with a partial unique index.

### 3.6 Household low-stock settings

**public.household_ingredient_settings**
- id UUID PRIMARY KEY DEFAULT gen_random_uuid()
- household_id UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE
- ingredient_id UUID NOT NULL REFERENCES ingredients(id)
- low_stock_threshold NUMERIC(14,3) NOT NULL CHECK low_stock_threshold >= 0
- unit_id UUID NOT NULL REFERENCES units(id)
- created_at, updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
- UNIQUE (household_id, ingredient_id)

The threshold unit must be dimensionally compatible with the ingredient's inventory unit. A missing setting means no low-stock alert.

### 3.7 Inventory batches

**public.inventory_items**
- id UUID PRIMARY KEY DEFAULT gen_random_uuid()
- household_id UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE
- ingredient_id UUID NULL REFERENCES ingredients(id)
- product_id UUID NULL REFERENCES products(id)
- storage_location_id UUID NOT NULL
- quantity NUMERIC(14,3) NOT NULL CHECK quantity >= 0
- unit_id UUID NOT NULL REFERENCES units(id)
- expiry_status TEXT NOT NULL CHECK expiry_status IN ('known','unknown','not_applicable')
- expiry_date DATE NULL
- received_at TIMESTAMPTZ NOT NULL DEFAULT now()
- notes TEXT NULL
- created_by UUID NOT NULL REFERENCES auth.users(id)
- created_at, updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
- UNIQUE (id, household_id) — required for household-consistent composite foreign keys from movements
- CHECK (num_nonnulls(ingredient_id, product_id) = 1)
- CHECK ((expiry_status = 'known' AND expiry_date IS NOT NULL) OR (expiry_status <> 'known' AND expiry_date IS NULL))
- FOREIGN KEY (storage_location_id, household_id) REFERENCES storage_locations(id, household_id)

Each row is one batch. Adding the same ingredient twice creates two batches. Zero-balance batches are retained for history but excluded from active inventory.

For ingredient batches, unit dimension must match the ingredient's configured/default unit dimension. For product batches, v0.1 tracks a count of packages using the count dimension; package net content remains product metadata. Partial-package depletion is not included in v0.1.

### 3.8 Immutable inventory movements

**public.inventory_movements**
- id UUID PRIMARY KEY DEFAULT gen_random_uuid()
- household_id UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE
- inventory_item_id UUID NOT NULL
- movement_type TEXT NOT NULL CHECK movement_type IN ('opening','consumption','waste','adjustment')
- quantity_delta NUMERIC(14,3) NOT NULL CHECK quantity_delta <> 0
- unit_id UUID NOT NULL REFERENCES units(id)
- reason TEXT NULL
- idempotency_key UUID NOT NULL
- performed_by UUID NOT NULL REFERENCES auth.users(id)
- created_at TIMESTAMPTZ NOT NULL DEFAULT now()
- UNIQUE (household_id, idempotency_key)
- FOREIGN KEY (inventory_item_id, household_id) REFERENCES inventory_items(id, household_id)

Sign rules:
- opening: positive
- consumption: negative
- waste: negative
- adjustment: positive or negative

Application/database operation must validate movement type against delta sign. UPDATE and DELETE are denied to normal application roles. Corrections are new compensating adjustments, never edits to prior movements.

## 4. Relationships and ownership

- Auth user → profile: one-to-one.
- User ↔ household: many-to-many through household_members.
- Household → invitations, locations, settings and inventory: one-to-many.
- Ingredient → aliases: one-to-many.
- Ingredient/product → inventory batches: one-to-many.
- Inventory batch → movements: one-to-many.
- Each batch belongs to exactly one household and one household location.

Global catalogue rows (categories, units, ingredients, aliases, products) are readable to authenticated users according to catalogue policy. Household records require active membership.

## 5. Inventory invariants

1. Batch quantity is never negative.
2. A movement and its balance change commit or roll back together.
3. Opening movement quantity equals the initial batch quantity.
4. Current batch quantity equals the sum of its signed movements.
5. Movement unit equals the batch stock unit; unit conversion occurs before writing a movement.
6. Idempotency is scoped to household and operation key.
7. A concurrent consume cannot overdraw a batch.
8. Adjustments require a reason and record the signed difference.
9. Waste and consumption are distinct movement types.
10. Expiry and low-stock dashboard values are derived from batch state and household settings.

Use a single transactional service/RPC for each stock mutation. The operation must lock or conditionally update the batch, verify the latest balance, update quantity and insert the movement in the same transaction. Do not perform a read-modify-write sequence in separate API calls.

## 6. Expiry and dashboard calculations

Evaluate expiry using the household timezone:
- expired: expiry_date < household-local current date
- expires today: expiry_date = household-local current date
- expiring soon: current date < expiry_date <= current date + 3 days
- good: expiry_date > current date + 3 days
- unknown / not applicable: corresponding explicit expiry_status

Only positive-balance batches appear in active expiry groups. Expired quantities are excluded from usable stock. Unknown and not-applicable batches are not classified as expired.

For each ingredient:
- usable_quantity = sum positive batch quantities in compatible units, excluding expired batches
- low_stock = a threshold exists AND usable_quantity <= threshold

## 7. Indexes and constraints

Recommended indexes:
- household_members(user_id, household_id) UNIQUE
- household_invitations(household_id, lower(email)) for pending invite lookup
- ingredient_aliases(locale, normalized_alias) UNIQUE
- products(barcode) UNIQUE
- storage_locations(household_id, archived_at, sort_order)
- inventory_items(household_id, ingredient_id, expiry_date) WHERE quantity > 0
- inventory_items(household_id, storage_location_id) WHERE quantity > 0
- inventory_items(household_id, product_id) WHERE quantity > 0
- inventory_movements(household_id, inventory_item_id, created_at DESC)
- inventory_movements(household_id, idempotency_key) UNIQUE

Use database constraints for local invariants and service validation for cross-table/dimensional rules.

## 8. Row-level security and authorization

Enable RLS on all tables in exposed schemas.

- profiles: user can read/update only their own profile.
- households: only active members can read; only owner can update/delete.
- household_members: members can read membership for their household; owner controls invitations and membership changes; users cannot promote themselves.
- invitations: owner can create/revoke; invitee can accept only with matching authenticated email and valid token.
- storage_locations, settings, inventory_items: active household members can read; owner/member can write; only owner can manage household-level membership/settings as defined by API policy.
- inventory_movements: household members can read; insert only through the authorized stock mutation path; normal roles cannot update/delete.
- global catalogue tables: authenticated read; write restricted to controlled seed/admin process.

Use a narrowly scoped membership-check helper if required to avoid RLS policy recursion. If implemented as SECURITY DEFINER, place it in a non-exposed schema, set a safe search_path, explicitly check auth.uid(), and revoke default PUBLIC execution. Never use user-editable user_metadata for authorization. Never expose Supabase service-role credentials to clients.

RLS is defense in depth; the API must also verify membership and role. Cross-household tests are release blockers.

## 9. API and transaction boundary

Suggested v0.1 endpoints:
- POST /households
- GET /households
- GET /households/{household_id}
- POST /households/{household_id}/invitations
- POST /invitations/accept
- DELETE /households/{household_id}/members/{member_id}
- GET /ingredients?query=
- GET /products/barcode/{barcode}
- GET/POST /households/{household_id}/locations
- GET/POST /households/{household_id}/inventory
- GET /households/{household_id}/inventory/{item_id}
- POST /households/{household_id}/inventory/{item_id}/consume
- POST /households/{household_id}/inventory/{item_id}/waste
- POST /households/{household_id}/inventory/{item_id}/adjust
- GET /households/{household_id}/dashboard

All write endpoints validate inputs, enforce household membership and accept an idempotency key where a retry could duplicate a result.

## 10. Migration and test plan

- Create schema through reviewed Supabase migrations.
- Seed units, categories, ingredients and aliases through repeatable seed scripts.
- Test fresh database setup and migration replay.
- Test constraints: negative quantity, missing/multiple stock subjects, invalid expiry combinations and cross-household location references.
- Test RLS for owner, member, unauthenticated user and unrelated household user.
- Test atomic stock mutation, concurrent consume, idempotent retry and movement reconciliation.
- Test timezone boundary conditions for expiry classification.

## 11. Deferred schema capabilities

Do not add recipes, meal plans, shopping lists, purchases, price observations, notifications or AI tables in the v0.1 migration unless a concrete v0.1 workflow requires them. Preserve clear extension points without prebuilding speculative modules.
