# KitchenOS

**A household kitchen and grocery management platform for web and mobile.**

KitchenOS helps households manage the complete food lifecycle: maintain a reliable pantry, plan meals, understand ingredient availability, prepare shopping lists, record purchases, track food spending, and reduce avoidable food waste.

The product is built around a practical question:

> What do we have, what can we cook, what do we need to buy, and what should we use next?

KitchenOS connects those answers instead of treating inventory, recipes, meal planning, shopping, and budgets as separate tools.

---

## Product goals

- Keep an accurate, understandable view of household food inventory.
- Make meal planning aware of ingredients already on hand.
- Turn meal plans and low-stock needs into useful grocery lists.
- Record purchases and reflect them in inventory without double-counting.
- Track food prices and household spending over time.
- Help households use food before it expires.
- Support multiple people sharing one household kitchen.

See [the product catalogue](docs/catalog.md) for the functional scope and [the architecture](docs/ARCHITECTURE.md) for the system design.

## Core capabilities

| Area | What it does |
|---|---|
| Households and members | Create a household, invite members, and control access by role |
| Ingredient catalogue | Maintain canonical ingredients, categories, units, aliases, and metadata |
| Pantry and inventory | Track stock by location and batch, including quantity, expiry, and adjustments |
| Recipes | Store recipes, serving sizes, ingredients, instructions, and substitutions |
| Meal planning | Plan meals and compare recipe requirements with available stock |
| Grocery lists | Combine manual needs, low-stock items, and meal-plan requirements |
| Purchases | Record purchased items, prices, quantities, and receipts; reconcile stock |
| Price tracking | Maintain price observations and support automated or manual price updates |
| Budget and analytics | Track spending, budgets, purchase history, and waste indicators |
| Notifications | Surface expiry, low-stock, shopping, and household updates |

## The central workflow

```text
Household setup
      |
      v
Ingredient catalogue -----> Recipes
      |                        |
      v                        v
Pantry / inventory <---- Meal planning
      |                        |
      +------> Availability <--+
                    |
                    v
              Grocery list
                    |
                    v
             Purchase record
                    |
                    v
          Inventory reconciliation
                    |
                    v
       Consumption / waste tracking
```

Inventory is the operational source of truth for what a household has. Purchases add stock, consumption removes stock, and corrections are recorded as traceable inventory movements. Meal planning reads inventory availability; it does not silently mutate stock.

## Product principles

1. **Inventory-first:** stock is represented explicitly and is the basis for availability calculations.
2. **Household-scoped:** every household-owned record has a clear ownership boundary.
3. **Traceable changes:** purchases, consumption, waste, and corrections create auditable movements.
4. **Deterministic core:** quantities, unit conversions, recipe scaling, availability, and totals are calculated by validated application logic.
5. **No silent reconciliation:** purchase confirmation and consumption are explicit operations with clear outcomes.
6. **Automation with provenance:** imported ingredient and price data records its source, observation time, and confidence/status; users can review or correct it.
7. **AI is optional assistance:** AI may suggest or extract information, but validated application workflows remain authoritative.
8. **Modular before distributed:** begin with a modular monolith; split services only when scale or team boundaries justify the operational cost.

## Architecture at a glance

KitchenOS is designed as a **modular monolith** with web and mobile clients, a shared application/API layer, and Supabase-managed PostgreSQL, Auth, and Storage.

- **Clients:** web application and mobile application.
- **Application:** domain modules for households, catalogue, inventory, recipes, planning, groceries, purchases, pricing, budgets, and notifications.
- **Data:** PostgreSQL with normalized relational tables, constraints, indexes, and household-aware Row Level Security (RLS).
- **Identity:** Supabase Auth; application authorization and database RLS enforce household membership and roles.
- **Background work:** scheduled or queued jobs for price refreshes, reminders, and other retryable integrations.
- **External data:** provider adapters and user-entered observations; no single external provider is assumed to be universally available.

The initial implementation direction is documented in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Technology choices are planned architecture, not a claim that every component is already implemented.

## Planned technology direction

| Concern | Direction |
|---|---|
| Web | Next.js / React / TypeScript |
| Mobile | React Native / Expo / TypeScript |
| Backend/API | Python, FastAPI and Pydantic |
| Database | Supabase PostgreSQL |
| Authentication | Supabase Auth |
| Authorization | PostgreSQL Row Level Security plus application policy checks |
| File storage | Supabase Storage |
| Validation | Pydantic at API boundaries |
| Testing | pytest, PostgreSQL integration tests, and end-to-end tests |
| Delivery | Docker where appropriate, CI/CD, separate staging and production environments |
| Observability | Structured logs, health checks, error reporting, and operational alerts |

The stack may be refined during implementation. Decisions should be recorded before introducing additional infrastructure or dependencies.

## Documentation

- [Product catalogue](docs/catalog.md) — modules, requirements, workflows, rules, and acceptance criteria.
- [System architecture](docs/ARCHITECTURE.md) — components, domain boundaries, data model direction, security, integrations, and deployment.
- [API reference](docs/API.md) — v0.1 routes and request conventions.
- [Database design](docs/DATABASE.md) — schema, invariants, RLS and migration workflow.
- [Security](docs/SECURITY.md) — trust boundaries and required controls.
- [Testing](docs/TESTING.md) — test strategy and release gates.
- [Deployment](docs/DEPLOYMENT.md) — environment and release workflow.
- [v0.1 implementation status](docs/releases/v0.1/IMPLEMENTATION_STATUS.md) — implemented versus unverified work.

## Delivery roadmap

### Foundation
- [ ] Confirm product requirements and domain terminology.
- [ ] Finalize normalized database schema and migration strategy.
- [ ] Configure Supabase project, environments, Auth, and RLS.
- [ ] Establish API conventions, validation, error handling, and test setup.
- [ ] Set up CI, structured logging, health checks, and backups.

### Core household workflows
- [ ] Household creation, invitations, membership, and roles.
- [ ] Ingredient catalogue, units, categories, and aliases.
- [ ] Pantry locations and batch-level inventory.
- [ ] Inventory movements, consumption, waste, and adjustments.
- [ ] Recipe catalogue and recipe ingredient requirements.
- [ ] Meal planning and deterministic ingredient availability.
- [ ] Grocery lists and purchase reconciliation.

### Financial and automation workflows
- [ ] Purchase history, item prices, and budget tracking.
- [ ] Manual price updates and provider-backed price observations.
- [ ] Ingredient catalogue update/import workflow with review and provenance.
- [ ] Expiry and low-stock notifications.
- [ ] Spending and waste analytics.

### Product expansion
- [ ] Complete responsive web experience.
- [ ] Mobile application and notification support.
- [ ] Receipt capture and assisted extraction.
- [ ] Optional AI-assisted recipe discovery and kitchen queries.

## Development status

**Current stage:** v0.1 backend foundation in progress on `feat/database-foundation`. The branch contains a schema review snapshot, FastAPI route implementations, endpoint tests and supporting documentation. The schema snapshot and seed have passed the PostgreSQL 17 CI smoke suite (including household, RLS, inventory idempotency, expiry and low-stock checks). The schema has not yet been applied to the connected Supabase project. See [v0.1 implementation status](docs/releases/v0.1/IMPLEMENTATION_STATUS.md).

## Run the API locally

Install the Python dependencies and start the API from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m app.main
```

The API listens on `http://127.0.0.1:8000`; interactive endpoint documentation is at `/docs`. Authentication routes are under `/api/v1/auth`.

## Contributing

Contributions are welcome. Please keep changes aligned with the product catalogue and architecture, preserve household data isolation, add tests for business rules, and document schema changes through migrations.

## License

Licensed under the [Apache License 2.0](LICENSE).
