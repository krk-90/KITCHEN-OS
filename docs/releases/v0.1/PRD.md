# KitchenOS v0.1 — Product Requirements Document

> Status: Scope baseline for implementation
> Release: v0.1 Foundation
> Product: Household kitchen inventory management
> Date: 2026-12-01

## 1. Summary

KitchenOS v0.1 provides a shared, household-scoped inventory system. A user can create an account and household, search a canonical ingredient catalogue, look up packaged products by barcode, add stock as separate batches, assign storage locations and expiry information, record consumption/waste/adjustments, and monitor low-stock and expiry conditions.

The release establishes trustworthy inventory data for later recipes, meal planning, grocery lists, price intelligence and automation.

## 2. Problem

Households often do not know exactly what food they have, where it is stored, how much remains or what should be used soon. Multiple household members may update stock independently, leading to duplicate purchases, stale quantities and avoidable food waste.

## 3. Product goal

For every active stock batch, KitchenOS must answer:
- What item is it?
- Which household owns it?
- Where is it stored?
- How much remains and in which unit?
- What is its expiry status?
- Who created or changed it, and why?

## 4. Target users

- Household owner: creates the household and manages membership.
- Household member: adds and manages shared stock.
- Future viewer role is explicitly deferred; v0.1 supports owner and member only.

A user may belong to multiple households. The active household is a client context, not an authorization boundary; every API operation must verify membership for the requested household.

## 5. In-scope capabilities

### AUTH-01 — Authentication
- Sign up, sign in, sign out and recover access using Supabase Auth.
- Maintain a minimal application profile linked to auth.users.
- Handle expired/invalid sessions and protected routes.
- Email verification behavior must follow the selected Supabase Auth project configuration; do not assume unverified users can access household data.

### HHD-01 — Household creation and sharing
- Create a household with a name, timezone, locale and currency.
- Creator becomes the household owner.
- Invite a member by email, accept or decline an invitation, revoke a pending invitation and remove a member.
- Roles: owner and member.
- Owner-only operations: invite/revoke/remove members and change household settings.
- Owner cannot leave while remaining the only owner; ownership transfer is deferred unless required to support safe account deletion.

### CAT-01 — Ingredient catalogue and search
- Search active canonical ingredients by name and alias.
- Support category and localized aliases where available.
- Display the ingredient's supported/default unit.
- Seed the initial catalogue from reviewed data.
- Global catalogue records are read-only to household members. A missing ingredient must produce a clear unsupported-item path rather than silently creating a global record.
- Search must be case-insensitive and tolerate leading/trailing whitespace.

### BAR-01 — Barcode product lookup
- Accept a barcode scan or manual barcode entry.
- Query the Open Food Facts product lookup API through the backend.
- Return product name, brand, barcode, image, package quantity/unit, ingredient text and allergens when supplied by the provider.
- Show provider attribution and fetched time.
- Cache successful lookups with source metadata and refresh policy.
- Allow manual correction of the data shown for the current inventory entry without modifying the provider's global source record.
- Unknown, invalid, rate-limited and unavailable lookups must have a usable manual-add fallback.
- Lookup never creates inventory by itself.

### LOC-01 — Storage locations
- Create default locations (Pantry, Refrigerator, Freezer) when a household is created.
- Allow members to add and rename custom locations.
- Allow owner/member to archive a location only when no active stock remains in it.
- Do not hard-delete locations referenced by inventory history.

### INV-01 — Batch inventory
- Add stock for a catalogue ingredient or a looked-up packaged product.
- Record quantity, unit, location, received date, optional expiry date and notes.
- Each addition creates a separate batch. Do not silently merge batches with different expiry dates or locations.
- Display batches and aggregated totals.
- Preserve zero-balance batches for audit history; exclude them from available stock.

### INV-02 — Stock movements
- Record opening stock, consumption, waste and adjustment movements.
- Every movement has an actor, timestamp, reason/type, quantity delta and idempotency key.
- Movement records are append-only through application workflows.
- Consumption and waste decrease stock; adjustment may increase or decrease stock.
- A stock correction must create an adjustment movement, not rewrite the prior movement history.
- A batch cannot become negative.

### DASH-01 — Low-stock and expiry dashboard
- Show low-stock ingredients based on household-configured thresholds.
- Show expired, expires-today, expiring-soon, good and unknown/not-applicable expiry states.
- Default expiring-soon window: 3 calendar days in the household timezone; make the threshold configurable later.
- Expired stock is excluded from usable stock for low-stock calculations.
- Dashboard data is derived from inventory and settings; it is not an independent source of truth.

## 6. Out of scope for v0.1

- Recipes, meal plans and recipe availability.
- Grocery lists, purchase records and checkout.
- Price comparisons, mandi/retailer feeds and automatic price updates.
- Receipt OCR, nutrition analytics and AI assistant.
- Barcode scanning hardware implementation beyond using a client scanning library; manual barcode entry remains available.
- Offline write synchronization.
- Push notifications and scheduled email reminders.
- Viewer/admin roles, complex permissions and multi-currency financial reporting.

## 7. Primary business rules

1. Household-owned records must be scoped by household_id and protected by API authorization plus PostgreSQL RLS.
2. A user can only read or mutate household data while an active membership exists.
3. The creator of a household is its first owner.
4. Each inventory batch belongs to exactly one household and one storage location in that same household.
5. An inventory batch references exactly one stock subject: ingredient OR packaged product.
6. Quantities use PostgreSQL NUMERIC, never floating-point types.
7. Units must be dimensionally compatible with the stock subject. v0.1 supports mass, volume and count as separate dimensions; no mass-to-volume conversion without ingredient-specific density.
8. Expiry date is optional, but unknown and not-applicable must be distinguishable from a known date.
9. Stock quantity cannot be negative.
10. Every opening, consume, waste or adjustment operation updates the batch balance and appends a movement in one database transaction.
11. Mutating operations accept an idempotency key so retries cannot duplicate a movement.
12. Global ingredient/product source data is separate from household inventory and user corrections.
13. Barcode lookup failure must not block manual inventory entry.
14. Dashboard states use the household timezone and only consider batches with positive quantity.
15. No UI hiding, client-side household ID or user-supplied role value is trusted as authorization.

## 8. User-facing success measures

- A new user can create a household and reach an empty inventory state.
- A member can add an ingredient batch in under one minute using catalogue search.
- A member can add a known packaged product by barcode or manual barcode entry.
- Every stock mutation is visible in history with actor, time and reason.
- Dashboard totals reconcile with active batch balances.
- Cross-household access tests return no data and cannot mutate another household's records.

## 9. Non-functional requirements

- Security: Supabase Auth, server-side membership checks, RLS, least-privilege database access, secrets only on server.
- Reliability: atomic stock mutations, idempotent retries and append-only movement history.
- Performance: paginated inventory queries; household and expiry indexes; bounded catalogue search.
- Accessibility: keyboard-accessible forms, labelled controls, clear validation messages and sufficient contrast.
- Responsive design: core add/view/consume flows work on mobile and desktop.
- Observability: request IDs, structured error logs and health endpoints in the API.
- Maintainability: migrations committed to Git, typed API contracts and automated tests.

## 10. Release acceptance gate

v0.1 is releasable only when:
- Authentication and household onboarding work end to end.
- Owner/member permissions are enforced in the API and RLS.
- Catalogue search and barcode lookup have graceful fallback behavior.
- Inventory batches, locations and expiry states work correctly.
- Consume, waste and adjustment operations are atomic, auditable and idempotent.
- Low-stock and expiry dashboard values reconcile with database records.
- Cross-household authorization tests pass.
- Critical user journeys pass on supported mobile and desktop viewports.
- Database migrations, environment configuration and setup documentation are reviewed.
- No known critical or high-severity security issue remains open.

## 11. Decisions to resolve before implementation

- **Resolved by ADR-006:** use Python + FastAPI + Pydantic for the v0.1 backend because the repository already contains the working authentication API and tests. Web/mobile clients remain planned TypeScript applications.
- Confirm Supabase Auth email-verification policy for initial registration.
- Confirm the barcode lookup provider's current API terms, fields, rate limits and attribution requirements.
- Confirm the initial ingredient seed dataset and its license.
- Confirm the exact supported unit catalogue and whether users may add custom units (recommended: no custom units in v0.1).
