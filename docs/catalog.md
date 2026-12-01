# KitchenOS Product Catalogue

> **Document status:** Product requirements baseline  
> **Product:** KitchenOS — household kitchen and grocery management  
> **Scope:** Complete household workflow across web and mobile

This catalogue defines what KitchenOS should do and the business rules that must remain true. It is a product specification, not a claim that every listed feature is already implemented.

## 1. Product vision

KitchenOS gives a household one dependable place to answer:

- What ingredients and food do we have?
- Where are they stored, how much remains, and when should they be used?
- What can we cook with the stock we already have?
- What meals are planned, and what ingredients are missing?
- What should we buy, what did we pay, and how is spending changing?
- Which ingredients or products need attention before they expire or run out?

The product connects inventory, recipes, meal planning, grocery lists, purchases, price tracking, and household collaboration into one workflow.

## 2. Users and roles

| Role | Responsibilities |
|---|---|
| Household owner | Creates household, manages members, settings, ownership and deletion |
| Admin | Manages household members and shared kitchen data |
| Member | Manages inventory, recipes, plans, lists and purchases |
| Viewer (optional) | Reads household data without changing it |

A user may belong to more than one household. All household-owned data must be isolated by household membership and authorization.

## 3. Functional modules

### CAT-01 — Identity and profiles
- Sign up, sign in, sign out, password recovery and session renewal through Supabase Auth.
- Maintain an application profile separately from authentication credentials.
- Store display name, avatar and user preferences.
- Support account deactivation/deletion through an explicit retention workflow.

**Acceptance:** unauthenticated requests cannot access protected household data; expired sessions are handled safely.

### CAT-02 — Household and membership
- Create a household with name, locale, timezone, currency and preferences.
- Invite members and allow invitation acceptance/revocation.
- Assign owner, admin, member and optional viewer roles.
- Transfer ownership and handle member departure.
- Support household-level settings such as preferred units and low-stock defaults.

**Rules:** every household resource belongs to one household; membership is checked on every protected operation; removal revokes access without deleting historical transactions.

### CAT-03 — Ingredient and product catalogue
- Maintain canonical ingredients, grocery products, categories, brands/varieties and descriptions.
- Support aliases, alternate spellings and localized names.
- Maintain units of measure and valid conversion rules.
- Search, filter, merge duplicates and archive obsolete entries.
- Import catalogue data from permitted external sources with provenance and review status.

**Rules:** aliases resolve to a canonical ingredient; mass, volume and count are not interchangeable without a valid conversion; imports must not silently overwrite household-specific data.

### CAT-04 — Pantry locations
- Create locations such as pantry, refrigerator, freezer, cabinet and custom shelves.
- Rename, reorder and archive locations.
- Move stock between locations while preserving quantity and batch history.

**Acceptance:** users can filter stock by location; a location containing stock cannot be deleted without an explicit move or resolution.

### CAT-05 — Inventory and stock batches
- Add stock by ingredient/product, quantity, unit, location, received/purchase date, expiry/best-before date and notes.
- Keep separate batches when expiry, location or provenance differs.
- Display batch details and aggregated totals.
- Adjust, transfer, consume, spoil or discard stock.
- Configure minimum stock thresholds and low-stock alerts.
- Show expired and soon-to-expire items.

**Rules:** quantities use decimal-safe numeric types; all stock changes create immutable inventory movements; stock cannot become negative by default; batch depletion uses a documented strategy such as earliest-expiry-first, with user override; corrections use adjustment movements rather than rewriting history.

### CAT-06 — Recipes
- Create, edit, archive, search and categorize recipes.
- Store ingredients, quantities, units, preparation notes, optional ingredients and instructions.
- Store preparation/cooking time, servings, tags, cuisine and optional images.
- Scale ingredient quantities for a selected serving count.
- Add substitutions and notes, clearly distinguishing suggestions from guaranteed equivalents.
- Support private recipes and household-shared recipes.

**Rules:** scaling is deterministic; unresolved free-text ingredients are excluded from exact stock calculations until mapped to catalogue ingredients.

### CAT-07 — Meal planning
- Plan recipes by date and meal slot (breakfast, lunch, dinner, snack or custom).
- Set serving counts and household visibility.
- View calendar and list layouts.
- Calculate ingredient demand for a day or planning period.
- Compare aggregate demand with available inventory.
- Identify available, insufficient, missing and unresolved ingredients.
- Move or duplicate meal-plan entries.

**Rules:** a plan is a forecast, not a stock movement; the same stock cannot be counted twice across planned meals; inventory is reduced only through an explicit consumption workflow.

### CAT-08 — Grocery lists
- Create multiple lists for a household, store or occasion.
- Add items manually or generate suggestions from meal shortages and low-stock thresholds.
- Aggregate compatible items and quantities.
- Track requested quantity, purchased quantity, unit, estimated price, priority, assignee and completion state.
- Retain the origin of an item (manual, meal plan, low stock).
- Support partial fulfilment and substitutions.

**Rules:** generated items remain suggestions until accepted; incompatible units are not merged; list edits do not mutate inventory.

### CAT-09 — Shopping and purchase records
- Record store, date, currency, totals, discounts, taxes and notes.
- Record purchase lines with product/ingredient, quantity, unit, unit price and line total.
- Link purchased lines to grocery-list items.
- Support receipt images and assisted extraction as optional capabilities.
- Support partial purchases, substitutions, returns and corrections.
- Confirm purchases to create inventory batches and movements.

**Rules:** drafts do not change stock; confirmation is explicit and idempotent; each line is reconciled once; returns/corrections use compensating records; actual paid prices remain distinct from estimated market prices.

### CAT-10 — Price tracking and comparison
- Record price observations by item, store/provider, location, package size, unit basis, currency, source and observed time.
- Support manual price entry and provider-backed automated updates.
- Normalize comparable prices only when units and currencies are compatible.
- Show observation age and flag stale/unavailable/unverified data.
- Compare historical household purchase prices with external estimates.

**Rules:** a price observation is not a guaranteed checkout price; every imported price retains source and timestamp; provider terms and access restrictions must be respected; manual entry remains available when automation fails.

### CAT-11 — Ingredient and product data updates
- Import reference data from configured, permitted data sources.
- Validate names, categories, aliases, units and external identifiers.
- Detect duplicate candidates and ambiguous matches.
- Stage uncertain updates for review.
- Record import runs, changed fields, source, timestamps and errors.

**Rules:** imports are idempotent; ambiguous matches require review; reference updates never rewrite inventory, recipe or purchase history.

### CAT-12 — Budgets and spending
- Set monthly or custom-period household budgets.
- Categorize purchase spending.
- Show actual spend versus budget and spending trends.
- Filter by period, store and category.
- Distinguish confirmed spend from estimates and planned spend.

**Rules:** actual spend is derived from confirmed purchase records; refunds/returns are represented explicitly; currency is stored with each financial record.

### CAT-13 — Expiry, low-stock and household notifications
- Notify users about soon-to-expire and expired batches.
- Notify about low-stock ingredients and upcoming planned-meal shortages.
- Notify about invitations and relevant household changes.
- Support user preferences, quiet hours and delivery channels.
- Avoid duplicate notifications for the same underlying event.

**Rules:** notifications are reminders, not authoritative inventory changes; failed delivery is retryable and observable.

### CAT-14 — Search and discovery
- Search ingredients, products, recipes, lists and inventory.
- Filter by category, location, expiry, dietary tags and availability.
- Suggest recipes based on available ingredients.
- Show missing ingredients and possible substitutions with clear confidence/limitations.

### CAT-15 — Analytics and waste insights
- Summarize inventory value where reliable cost data exists.
- Show purchase and category spending trends.
- Track food discarded/expired and identify recurring waste.
- Show frequently used and unused ingredients.
- Provide household-level reporting with date filters.

**Rules:** analytics must disclose whether values are actual, estimated or incomplete; reports must respect household access boundaries.

### CAT-16 — AI-assisted capabilities (later phase)
- Assist with recipe discovery and meal suggestions.
- Extract structured items from receipts or user input.
- Answer questions about household inventory and recipes.
- Suggest grocery lists and substitutions.
- Explain why an ingredient is considered unavailable.

**Guardrails:** AI output is a suggestion; validate all structured output; require user confirmation before creating purchases or changing stock; do not let model output bypass authorization or business rules; retain provenance for extracted data.

## 4. End-to-end user journeys

### Journey A — First-time household setup
1. User creates an account and verifies/signs in according to configured Auth policy.
2. User creates a household and selects locale, currency and preferred units.
3. Owner invites household members.
4. Household creates pantry locations.
5. Members add commonly used ingredients and initial stock.

**Success:** household members can access shared kitchen data according to role, and unrelated users cannot.

### Journey B — Add and manage pantry stock
1. Member selects an ingredient.
2. Enters quantity, unit, location and optional batch dates.
3. System validates unit compatibility and creates a stock batch plus opening movement.
4. Pantry totals and low-stock state are recalculated.
5. Member can transfer, consume, adjust or discard stock through explicit actions.

**Success:** batch balances reconcile with movements and the ingredient total.

### Journey C — Recipe to meal plan
1. Member selects or creates a recipe.
2. Chooses a date, meal slot and serving count.
3. System scales ingredient requirements.
4. Availability engine compares aggregate demand with eligible stock.
5. UI displays available, short and unresolved ingredients.

**Success:** planning does not mutate inventory or double-count stock.

### Journey D — Meal plan to grocery list
1. Member selects shortages from one or more planned meals.
2. System groups compatible ingredient requirements.
3. Member reviews and accepts suggestions.
4. Accepted items are added or merged into an active list.
5. Low-stock suggestions can be added separately.

**Success:** no incompatible quantities are merged and list edits do not affect stock.

### Journey E — Purchase to inventory
1. Member records store and purchased lines.
2. Items are matched to grocery-list entries where possible.
3. Purchase remains a draft while being edited.
4. Member confirms the received quantities.
5. System creates purchase-linked batches and movements exactly once.
6. Grocery-list fulfilment status is updated.

**Success:** a retry cannot create duplicate inventory; partial fulfilment is supported.

### Journey F — Price update
1. Scheduled job or user requests an update.
2. Provider adapter retrieves permitted source data.
3. System validates product match, package size, unit, currency and timestamp.
4. Observation is stored with source and status.
5. Comparable prices are shown; uncertain matches are queued for review.

**Success:** source and observation time are visible; stale or incomparable data is not presented as current fact.

## 5. Cross-cutting business rules

1. **Household isolation:** every household-owned record is scoped to a household and protected by database RLS.
2. **Authorization:** UI visibility is not authorization; enforce permissions in API and database policies.
3. **Inventory ledger:** movements are the audit trail; batch balances must reconcile with movement history.
4. **Decimal precision:** use decimal/numeric types for quantities and money.
5. **Unit safety:** only dimensionally valid conversions are allowed.
6. **Idempotency:** purchase confirmation, imports and scheduled jobs must tolerate retries.
7. **Provenance:** imported prices and catalogue updates retain source and observation time.
8. **No silent side effects:** planning and list editing do not change stock.
9. **AI boundaries:** AI suggestions require validation and, for consequential actions, user confirmation.
10. **Auditability:** important membership, inventory and purchase changes retain actor and timestamp.

## 6. Non-functional requirements

| Area | Requirement |
|---|---|
| Security | Supabase Auth, least privilege, RLS, validated API inputs, secure secrets |
| Privacy | Household data isolation, data minimization, documented retention/deletion |
| Reliability | Transactional writes for inventory/purchase reconciliation; safe retries |
| Performance | Paginated lists, indexed household queries, bounded search and reporting |
| Accessibility | Keyboard navigation, semantic controls, readable contrast and labels |
| Responsive UX | Usable on phone, tablet and desktop |
| Localization | Household timezone, locale, currency and unit preferences |
| Observability | Structured logs, correlation IDs, health checks and error alerts |
| Maintainability | Modular domain boundaries, migrations, tests and architecture decisions |
| Backup/recovery | Automated backups and a tested restore procedure |

## 7. Delivery priorities

### P0 — Product foundation
- Identity, profiles, household, membership and roles.
- Ingredient catalogue, units and pantry locations.
- Inventory batches and immutable movements.
- Core API conventions, migrations, RLS and automated tests.

### P1 — Core kitchen workflows
- Recipes and serving scaling.
- Meal planning and availability calculation.
- Grocery lists and shortage generation.
- Purchase records and idempotent inventory reconciliation.

### P2 — Household value
- Expiry and low-stock reminders.
- Price observations and manual price management.
- Budgets, purchase history and spending reports.
- Responsive web and mobile workflows.

### P3 — Automation and intelligence
- Provider-backed catalogue and price updates.
- Receipt extraction.
- Recipe recommendations and inventory assistant.
- Advanced waste and spending insights.

## 8. Release acceptance checklist

- [ ] Household authorization and RLS tests pass, including cross-household denial tests.
- [ ] Inventory movement and batch reconciliation tests pass.
- [ ] Unit conversion and decimal precision tests pass.
- [ ] Purchase confirmation is idempotent under retries.
- [ ] Meal planning and grocery generation do not mutate inventory.
- [ ] Price observations show source, currency, unit basis and timestamp.
- [ ] Background jobs are retryable and observable.
- [ ] Critical flows work on mobile and desktop.
- [ ] Migrations, backups and restore procedures are documented and tested.
- [ ] Security review and production readiness review are complete.
