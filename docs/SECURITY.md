# KitchenOS Security — v0.1

## Trust boundaries

1. Supabase Auth authenticates the user.
2. FastAPI validates the access token and derives the user ID from Supabase Auth.
3. Household membership and role checks are enforced by PostgreSQL RLS and transactional RPCs.
4. Third-party product data is untrusted input and is normalized before caching.
5. The service-role key is server-only and bypasses RLS.

## Required controls

- Never trust a client-supplied household ID, user ID or role as proof of authorization.
- All household-owned public-schema tables must have RLS enabled.
- Never use user-editable `user_metadata` for authorization.
- Never expose `supabase_service_role_key` to browser/mobile code or return it in API responses.
- Invitation tokens are random, short-lived, single-use and stored only as SHA-256 hashes.
- Invitation acceptance checks the authenticated JWT email against the invitation email.
- The last household owner cannot be removed.
- Inventory changes are transactional, idempotent and append-only.
- Product provider URLs are accepted only over HTTPS.
- Do not log access tokens, refresh tokens, passwords, raw invitation tokens or provider payloads containing unnecessary personal data.
- Validate all API input with Pydantic and all database invariants with constraints/RPCs.
- Use bounded request timeouts for database and provider calls.

## Known v0.1 security work still required

- Execute RLS tests against a live/local Supabase database for anonymous, owner, member and unrelated-household users.
- Review grants/default privileges on the target project and confirm Data API exposure settings.
- Add rate limiting to invitation and barcode endpoints before public launch.
- Configure CAPTCHA/email verification and abuse controls in Supabase Auth.
- Add dependency/container scanning and secret scanning to CI.
- Review invitation token delivery and account-deletion/household-retention behavior.
- Run Supabase security and performance checks after migration.

No production security certification is implied by the current branch.
