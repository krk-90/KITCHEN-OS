# KitchenOS System Architecture

> **Status:** Proposed implementation architecture  
> **Architecture style:** Modular monolith  
> **Database:** Supabase PostgreSQL  
> **Data normalization:** 3NF for transactional relational data  
> **Clients:** Web and mobile

## 1. Architecture goals

KitchenOS is a household kitchen and grocery management product. The architecture must make inventory and purchase records trustworthy, protect household data, support web and mobile clients, and remain operable by a small engineering team.

The initial system is a **modular monolith**, not a microservices system. Domain modules have explicit boundaries but share one deployable backend and one PostgreSQL database. This avoids distributed transactions, unnecessary service operations and premature infrastructure.

## 2. High-level system context

```mermaid
flowchart TB
    WEB[Web client]
    MOBILE[Mobile client]
    API[FastAPI application]
    AUTH[Supabase Auth]
    DB[(Supabase PostgreSQL)]
    STORAGE[Supabase Storage]
    WORKER[Background worker / scheduler]
    PROVIDERS[Price and catalogue providers]
    OBS[Logs, metrics and error reporting]

    WEB --> API
    MOBILE --> API
    WEB --> AUTH
    MOBILE --> AUTH
    API --> AUTH
    API --> DB
    API --> STORAGE
    WORKER --> DB
    WORKER --> PROVIDERS
    WORKER --> OBS
    API --> OBS
```

Clients authenticate with Supabase Auth and send access tokens to the API. The API validates identity, applies application policies, and accesses PostgreSQL through a controlled data-access layer. Database RLS provides defense in depth for household-scoped data.

## 3. Technology direction

| Layer | Proposed technology | Responsibility |
|---|---|---|
| Web client | Next.js, React, TypeScript | Responsive household experience |
| Mobile client | React Native with Expo, TypeScript | iOS/Android experience |
| Backend | Python, FastAPI, Pydantic | API, validation, domain orchestration |
| Database | Supabase PostgreSQL | Relational source of truth |
| Identity | Supabase Auth | Sign-up, sign-in, JWT/session lifecycle |
| Authorization | Application policies + PostgreSQL RLS | Household and role boundaries |
| Object storage | Supabase Storage | Recipe images and receipt attachments |
| Background jobs | Worker + scheduler (initially a simple deployable worker) | Price refreshes, imports and reminders |
| API contract | OpenAPI | Client integration and API documentation |
| Testing | pytest; client test tooling; Playwright for web E2E | Unit, integration and end-to-end quality |
| Delivery | GitHub Actions; Docker for backend/worker | CI, build and deployment |
| Observability | Structured logs, health checks and error reporting | Production diagnosis |

These are proposed defaults, not assertions about existing repository implementation. Choose managed services and dependencies only when the operational benefit justifies them.

## 4. Backend modular monolith

Organize code by business capability, not by generic technical folders alone.

```text
backend/
  app/
    main.py
    core/
      config.py
      security.py
      database.py
      errors.py
      logging.py
    modules/
      identity/
      households/
      catalogue/
      units/
      pantry/
      inventory/
      recipes/
      meal_planning/
      groceries/
      purchases/
      pricing/
      budgets/
      notifications/
      analytics/
    integrations/
      supabase/
      price_providers/
      catalogue_providers/
      storage/
    jobs/
      price_refresh.py
      catalogue_import.py
      expiry_notifications.py
    tests/
      unit/
      integration/
  migrations/
```

Each module should own:
- Domain entities and business rules.
- Input/output schemas.
- Application services/use cases.
- Repository/data-access interfaces and implementations.
- API routes where that module exposes HTTP operations.
- Unit and integration tests.

Modules communicate through explicit service interfaces or application events. Avoid circular imports and direct access to another module's internal implementation. Keep cross-module workflows orchestrated at the application-service layer.

### Module responsibilities

| Module | Owns |
|---|---|
| Identity | Current user context and profile integration |
| Households | Household, membership, invitations and role policy |
| Catalogue | Ingredients, products, aliases and categories |
| Units | Units, dimensions and conversion rules |
| Pantry | Storage locations |
| Inventory | Batches, movements, stock availability and thresholds |
| Recipes | Recipes, recipe ingredients and scaling |
| Meal planning | Calendar entries and aggregate ingredient demand |
| Groceries | Lists, list items and suggestions |
| Purchases | Purchase drafts, lines, confirmation and returns |
| Pricing | Price observations and provider normalization |
| Budgets | Budget periods and spending summaries |
| Notifications | Notification preferences, delivery and deduplication |
| Analytics | Read-only reports and derived metrics |

## 5. Data architecture and 3NF

PostgreSQL is the source of truth for transactional data. Keep entities normalized and represent relationships explicitly. Denormalized totals or reporting projections may be introduced only as derived, rebuildable data with a documented consistency strategy.

### Core entity relationship view

```mermaid
erDiagram
    profiles ||--o{ household_members : joins
    households ||--o{ household_members : contains
    households ||--o{ pantry_locations : has
    households ||--o{ inventory_batches : owns
    ingredients ||--o{ inventory_batches : identifies
    pantry_locations ||--o{ inventory_batches : stores
    inventory_batches ||--o{ inventory_movements : changes
    households ||--o{ recipes : owns
    recipes ||--o{ recipe_ingredients : contains
    ingredients ||--o{ recipe_ingredients : referenced_by
    households ||--o{ meal_plan_entries : plans
    recipes ||--o{ meal_plan_entries : selected_for
    households ||--o{ grocery_lists : creates
    grocery_lists ||--o{ grocery_list_items : contains
    ingredients ||--o{ grocery_list_items : requested
    households ||--o{ purchases : records
    purchases ||--o{ purchase_lines : contains
    ingredients ||--o{ purchase_lines : identifies
    purchase_lines ||--o{ inventory_batches : received_as
    ingredients ||--o{ price_observations : priced
```

This is a conceptual relationship map; implementation schema and cardinalities must be finalized through migrations and reviewed constraints.

### Proposed table groups

**Identity and household**
- `profiles`: application profile keyed to Supabase Auth user ID.
- `households`: household name, locale, timezone, currency and preferences.
- `household_members`: household/user membership, role, status and timestamps.
- `household_invitations`: invitation token hash, intended email, role, expiry and status.

**Reference data**
- `ingredient_categories`
- `ingredients`
- `ingredient_aliases`
- `products` (retail/package identity where distinct from ingredient identity)
- `units`
- `unit_conversions`

**Pantry and inventory**
- `pantry_locations`
- `inventory_batches`
- `inventory_movements`
- `stock_thresholds`

**Recipes and planning**
- `recipes`
- `recipe_ingredients`
- `recipe_instructions` (or ordered instruction fields)
- `meal_plan_entries`

**Grocery and purchase**
- `grocery_lists`
- `grocery_list_items`
- `purchases`
- `purchase_lines`
- `purchase_line_reconciliations` (or equivalent idempotency/reconciliation record)

**Price, budgets and notifications**
- `price_sources`
- `price_observations`
- `budgets`
- `budget_categories` if required
- `notification_preferences`
- `notifications`
- `job_runs` / `import_runs`

### Normalization and integrity rules

- Use primary keys, foreign keys, unique constraints and check constraints.
- Avoid storing repeated ingredient names in transactional rows; reference catalogue IDs.
- Keep aliases and many-to-many relationships in separate tables.
- Store currency codes and unit identifiers with numeric values.
- Use PostgreSQL `numeric` for quantities and monetary values where precision matters.
- Store timestamps as `timestamptz`; render them in the household timezone.
- Use explicit status columns with constrained values or lookup tables.
- Add `created_at`, `updated_at`, and actor references where useful.
- Index household foreign keys and common filter/sort columns.
- Use soft deletion/archive only where historical references must remain valid; do not use it as a substitute for access control.

## 6. Inventory ledger and transaction design

Inventory is the authoritative record of household stock.

An inventory batch represents a quantity of one ingredient/product at a location with relevant batch attributes. Inventory movements record additions, consumption, transfers, waste and adjustments.

Example movement types:
- `opening_balance`
- `purchase_received`
- `consumption`
- `waste`
- `transfer_out`
- `transfer_in`
- `adjustment_in`
- `adjustment_out`
- `return_to_stock`

### Required invariants
1. Every movement belongs to a household and references the relevant batch.
2. Movement quantity is positive; direction/type determines its effect.
3. A transfer has paired out/in effects within one database transaction.
4. Batch balance equals opening quantity plus signed movements.
5. A purchase line can be reconciled into inventory only once.
6. A correction is a compensating movement, not a destructive edit of history.
7. All operations validate household membership and unit compatibility.

Use a PostgreSQL transaction for multi-row stock changes. Consider a database function/RPC for purchase confirmation and complex inventory operations so idempotency and atomicity are enforced close to the data.

## 7. API design

Expose versioned REST endpoints under `/api/v1`. Use resource-oriented routes and consistent pagination, filtering, validation and error formats.

Example route groups:
- `/auth/me`
- `/households`, `/households/{household_id}/members`
- `/ingredients`, `/products`, `/units`
- `/households/{household_id}/locations`
- `/households/{household_id}/inventory/batches`
- `/households/{household_id}/inventory/movements`
- `/recipes`, `/recipes/{recipe_id}`
- `/households/{household_id}/meal-plans`
- `/households/{household_id}/grocery-lists`
- `/households/{household_id}/purchases`
- `/households/{household_id}/price-observations`
- `/households/{household_id}/budgets`

API conventions:
- Validate request and response payloads with Pydantic.
- Use stable resource IDs; do not trust household IDs supplied by a client without membership checks.
- Use cursor or bounded offset pagination for collections.
- Use idempotency keys for operations such as purchase confirmation.
- Return consistent error codes and validation details.
- Publish and maintain the OpenAPI contract.
- Never expose service-role credentials to clients.

## 8. Authentication and authorization

1. Supabase Auth handles credentials and issues access tokens.
2. Clients send the access token as a bearer token to FastAPI.
3. Backend verifies token signature/claims using the supported Supabase verification approach and obtains the authenticated user ID.
4. Application services check household membership and role.
5. Database RLS policies enforce household scoping as defense in depth.

### RLS policy principles
- Enable RLS on every household-owned table.
- Access is granted only when the authenticated user has an active membership in the row's household.
- Role-sensitive mutations check the required role.
- Related-table policies must not create indirect data leaks.
- Test cross-household reads and writes explicitly.
- Use the Supabase service role only in trusted server-side environments; it bypasses RLS and must never reach a browser/mobile bundle.

## 9. Background processing and external integrations

Keep slow or retryable work out of user-facing request handlers.

Initial jobs:
- Refresh configured price observations.
- Import and validate ingredient/product catalogue data.
- Generate expiry and low-stock notifications.
- Process receipt extraction (later phase).

Each job needs:
- Unique run ID and idempotency strategy.
- Bounded retries with exponential backoff and jitter.
- Timeout and rate-limit handling.
- Provider-specific adapter and normalized internal output.
- Structured logs, status and error details.
- Dead-letter/manual-review path for repeatedly failing or ambiguous records.

Do not assume every retailer exposes a public price API. Support manual updates and provider adapters; comply with provider terms and applicable data rights. Store source, observed time, currency, package size and unit basis for every price observation.

## 10. Security and privacy

- Keep secrets in environment/secret management, never source control.
- Apply least privilege to database roles, API credentials and storage buckets.
- Validate all inputs and uploaded file types/sizes.
- Use private storage buckets for receipts and private household assets, with short-lived signed URLs where appropriate.
- Enforce RLS and API authorization for every household operation.
- Add rate limits to authentication-adjacent and expensive endpoints.
- Protect invitation tokens; store token hashes and enforce expiry/one-time use.
- Avoid logging access tokens, passwords, receipt contents or unnecessary personal data.
- Define account deletion, household deletion and retention behavior.
- Add dependency and container vulnerability scanning to CI.

## 11. Deployment and environments

Maintain separate development, staging and production environments.

| Environment | Purpose | Data |
|---|---|---|
| Local | Developer workflow and automated tests | Synthetic/local test data |
| Staging | Integration, migration and release verification | Synthetic or sanitized data |
| Production | Real household usage | Live user data |

Production readiness requirements:
- Backend and worker container images are reproducible.
- CI runs formatting, linting, type checks, unit tests, integration tests and security checks.
- Database changes are versioned migrations and applied in a controlled release step.
- Health/readiness endpoints expose service health without leaking secrets.
- Logs are structured and include request/correlation IDs.
- Alerts cover API errors, job failures, database connectivity and resource saturation.
- Backups are configured and restore is tested.
- Deployments support rollback; schema migrations follow expand/contract practices.
- Secrets and provider credentials are environment-specific.

## 12. Testing strategy

**Unit tests**
- Unit conversions and validation.
- Recipe scaling.
- Availability calculation and aggregate demand.
- Low-stock and expiry classification.
- Price normalization and currency handling.

**Integration tests**
- Repository operations against PostgreSQL.
- RLS policies for owner/admin/member/viewer and cross-household denial.
- Inventory movement transactions.
- Purchase confirmation and idempotent retries.
- Background job retry and duplicate handling.

**End-to-end tests**
- Household onboarding and invitation acceptance.
- Add stock, create recipe, plan meal and generate grocery list.
- Record purchase and verify inventory reconciliation.
- Verify mobile and desktop critical paths.

Test business invariants and failure cases, not only successful HTTP responses.

## 13. Observability and operations

- `/health/live`: process is alive.
- `/health/ready`: required dependencies are reachable.
- Structured logs with timestamp, severity, service, request ID, actor ID (non-sensitive), and error context.
- Metrics for request latency/error rate, database pool, job duration/failure/retry and provider rate limits.
- Alerts for sustained failures and failed scheduled jobs.
- Runbooks for database outage, provider outage, failed migration, bad deployment, data correction and restore.
- Document backup frequency, retention, RPO and RTO before production launch.

## 14. Architecture decision records

Record material decisions in `docs/adr/` before introducing significant new infrastructure.

Initial decisions:
- **ADR-001:** Start with a modular monolith; split services only when justified by scale, ownership or independent deployment needs.
- **ADR-002:** Supabase PostgreSQL is the transactional source of truth.
- **ADR-003:** Normalize core transactional entities to 3NF; derived read models must be rebuildable.
- **ADR-004:** Inventory changes are represented by an auditable movement ledger.
- **ADR-005:** AI and external data providers cannot bypass deterministic business rules or user confirmation.

## 15. Implementation sequence

1. Repository conventions, environment configuration, CI, FastAPI skeleton and test harness.
2. Supabase project setup, migration workflow, profiles, households, memberships and RLS.
3. Ingredient catalogue, units, pantry locations and inventory ledger.
4. Recipe management and deterministic serving scaling.
5. Meal planning and availability engine.
6. Grocery lists and shortage generation.
7. Purchase workflow and atomic inventory reconciliation.
8. Price observations, provider adapters, budgets and notifications.
9. Web/mobile polish, analytics and optional AI assistance.
10. Staging-to-production release, security review, backup/restore drill and operational runbooks.

Do not start with agents or RAG. First make household access, inventory, quantities, purchases and core workflows correct, testable and dependable.
