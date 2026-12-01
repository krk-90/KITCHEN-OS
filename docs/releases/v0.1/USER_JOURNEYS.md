# KitchenOS v0.1 — User Journeys

This document describes the end-to-end user journeys included in the v0.1 Foundation release.

## Journey 1 — Register and create a household

**Actor:** New user

1. User opens KitchenOS.
2. User creates an account using the configured Supabase Auth method.
3. User verifies email if verification is enabled by the project configuration.
4. User signs in and completes a minimal profile.
5. User selects Create household.
6. User enters household name; timezone and locale are prefilled but editable.
7. Backend creates the household and its owner membership atomically.
8. Backend creates default Pantry, Refrigerator and Freezer locations.
9. User lands on the household inventory dashboard.

**Success state:** the creator is an owner, default locations exist, and no other user can access the household.

**Failure/edge cases**
- Duplicate or invalid email: show Auth error without creating a household.
- Household name empty or whitespace-only: reject.
- Household creation request retried: use an idempotency key or safely prevent duplicate onboarding.
- Default location creation fails: household setup transaction rolls back or can be safely resumed without duplicates.
- User session expires: require re-authentication before protected actions.

## Journey 2 — Invite and add a household member

**Actor:** Household owner and invitee

1. Owner opens Household settings.
2. Owner enters the invitee email.
3. Backend verifies owner permission and creates a time-limited invitation with a hashed token.
4. Invitation is sent through the configured email provider.
5. Invitee opens the invitation link and signs in or registers.
6. Backend validates token hash, expiry, revocation and invited email.
7. Backend creates an active member membership and marks the invitation accepted atomically.
8. Invitee selects the household and sees shared inventory.

**Success state:** the new member can access household data; unrelated users cannot.

**Failure/edge cases**
- Non-owner tries to invite: reject with 403.
- Expired/revoked/used token: reject and offer a new invitation.
- Email mismatch: reject; do not attach membership to another account.
- Existing active member: return a safe already-member response.
- Duplicate invitation: reuse or replace the pending invitation according to policy; never create multiple active memberships.
- Member removed: subsequent API requests lose access immediately.

## Journey 3 — Find an ingredient and add a stock batch

**Actor:** Owner or member

1. User opens Inventory and chooses Add item.
2. User searches the ingredient catalogue.
3. User selects the canonical ingredient.
4. User enters quantity and supported unit.
5. User selects a storage location.
6. User chooses an expiry state: enter a date, unknown, or not applicable.
7. User optionally enters received date and notes.
8. Backend validates household membership, unit compatibility, quantity and location ownership.
9. Backend creates an inventory batch and opening movement in one transaction.
10. UI displays the new batch and updated dashboard totals.

**Success state:** one batch exists with a matching opening movement and the expected quantity.

**Failure/edge cases**
- Search returns no result: show no-match state; do not create a global ingredient implicitly.
- Quantity is zero, negative, malformed or excessive: reject with field-level validation.
- Unit dimension mismatch: reject.
- Location belongs to another household: reject.
- Expiry date is invalid: reject.
- Request is retried: idempotency prevents a duplicate batch/movement.

## Journey 4 — Look up a packaged product by barcode

**Actor:** Owner or member

1. User selects Scan product or Enter barcode.
2. Client captures/validates barcode text.
3. Backend checks its product cache.
4. If cache is missing/stale, backend calls the configured Open Food Facts adapter.
5. Backend normalizes returned fields and records source, provider product ID and fetched timestamp.
6. UI displays the product details and any available package size, ingredient text and allergen information.
7. User reviews the result and chooses Add to inventory.
8. User enters stock quantity, unit, location and expiry information.
9. Backend creates the product batch and opening movement.

**Success state:** barcode lookup and inventory creation are separate actions; lookup alone never changes stock.

**Failure/edge cases**
- Unknown barcode: show manual-add fallback.
- Provider timeout/rate limit: show retry and manual-add options.
- Incomplete provider data: label missing fields; never invent values.
- Barcode maps to an existing product: reuse the canonical product record.
- User correction: store household-specific correction/entry data without overwriting provider-sourced global fields.

## Journey 5 — Consume stock

**Actor:** Owner or member

1. User opens an inventory batch or selects an ingredient's stock.
2. User chooses Consume.
3. UI shows current batch balance and unit.
4. User enters quantity and optional note.
5. Backend checks membership, unit and current balance.
6. Backend atomically decreases the batch balance and appends a negative consumption movement.
7. UI refreshes batch quantity, aggregate inventory and low-stock state.

**Success state:** balance after operation equals balance before minus consumed quantity; one movement records the action.

**Failure/edge cases**
- Consume more than available: reject; no partial mutation.
- Concurrent consumption: only operations that fit the latest balance succeed.
- Retry with same idempotency key: return original result, do not subtract twice.
- Zero/negative quantity: reject.
- Batch belongs to another household: return not found/forbidden without leaking its existence.

## Journey 6 — Record food waste

**Actor:** Owner or member

1. User selects a batch and chooses Mark as waste.
2. User enters quantity and optional reason (expired, spoiled, damaged, other).
3. Backend validates quantity and authorization.
4. Backend decreases stock and appends a waste movement atomically.
5. Dashboard and batch history refresh.

**Success state:** waste is distinguishable from consumption in history and reporting.

**Failure/edge cases:** same concurrency, unit, negative-stock and idempotency rules as consumption.

## Journey 7 — Adjust stock after a physical count

**Actor:** Owner or member

1. User selects a batch and chooses Adjust quantity.
2. UI displays current quantity.
3. User enters the physically counted quantity and a required reason.
4. Backend calculates the signed difference.
5. Backend atomically updates the balance and appends an adjustment movement.
6. UI shows before/after quantity and adjustment reason.

**Success state:** the adjustment is auditable; prior movements are unchanged.

**Failure/edge cases**
- No reason: reject.
- New quantity negative: reject.
- No quantity difference: return no-op without creating a movement.
- Concurrent change: detect conflict or re-read and require confirmation; do not silently overwrite a newer value.

## Journey 8 — Review low-stock and expiry dashboard

**Actor:** Owner or member

1. User opens the household dashboard.
2. Backend calculates usable quantities per ingredient using positive-balance, non-expired batches.
3. Ingredients at or below their configured low-stock threshold appear in Low stock.
4. Batches are grouped into Expired, Expires today, Expiring soon, Good and Unknown/not applicable.
5. User opens an alert to view its contributing batches and locations.
6. User can navigate to a batch and consume, waste or adjust it.

**Success state:** dashboard totals and statuses are derived from current inventory and household timezone.

**Rules**
- Expiry is evaluated using the household timezone.
- Expiring soon defaults to the next 3 calendar days, inclusive of today only in the separate Expires today category.
- Expired stock is not counted as usable stock.
- Unknown/not-applicable expiry is not treated as expired.
- Zero-balance batches do not appear as active alerts.
- Low-stock threshold is configured per household and ingredient; no threshold means no low-stock alert until configured.

## Journey 9 — Switch between households

**Actor:** User belonging to multiple households

1. User opens the household switcher.
2. UI lists only households for which the current user has active membership.
3. User selects another household.
4. Client changes active household context.
5. Every subsequent API request includes the selected household identifier.
6. Backend independently verifies membership and returns only that household's data.

**Success state:** switching context changes visible data without changing authorization rules.

## Global error and recovery behavior

- All mutating requests use request validation and a stable idempotency key.
- API errors return a consistent machine-readable code and safe user-facing message.
- Authorization failures do not disclose whether another household's record exists.
- External product provider failure never blocks manual ingredient entry.
- Database transaction failure leaves neither a partial batch balance nor a partial movement.
- Important stock actions display a success/failure state only after the server confirms the result.
