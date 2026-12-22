# AlaTrace two-sided platform: engineering implementation plan

**Status:** Proposed implementation plan  
**Target branch:** `feature/two-sided-platform-foundation`  
**Base:** `main` at `1d10461f0836134a487f8c2cfd2427946dad8688`  
**Strategy:** Extend the current application. Preserve existing exporter workflows and public/private evidence-sharing behaviour while adding organisation-to-organisation collaboration and a buyer workspace.

## 1. Product outcome

Evolve AlaTrace from an exporter-led traceability and evidence-preparation application into a connected supply-chain platform with two first-class experiences:

- **AlaTrace Origin:** existing exporter, aggregator and cooperative workflows for farmer/farm onboarding, harvest and collection records, batch formation, shipments, documents, screening and compliance evidence.
- **AlaTrace Verify:** authenticated buyer workspace for discovering/accepting supplier relationships, viewing authorised supplier and shipment evidence, monitoring portfolio readiness and requesting remediation.

The existing public `/buyers` page remains a marketing page. The authenticated buyer workspace will use a distinct route (proposed `/(app)/buyer`) and must not be confused with public share links.

## 2. Repository baseline and constraints

The current codebase provides:

- FastAPI backend, SQLAlchemy models, PostgreSQL/PostGIS and Alembic migrations.
- Next.js frontend with a shared authenticated application shell.
- A single `organization_id` on `User`; the current role enum is `admin`, `compliance_reviewer`, `field_agent`, and `exporter_staff`.
- Organisation-owned farmer, farm, batch, shipment and evidence records, with ownership checks in API routes.
- `shipment_shares` token links tied to an organisation, shipment and declaration, including expiry/revocation and buyer-entered DDS references.
- Existing audit logging, farmer consent fields and immutable declaration/risk records.
- Alembic revisions through `0007_consent_import_offline`. The migration runner stamps pre-Alembic databases at `0001_baseline` and upgrades them to head.
- CI runs backend tests against PostGIS and performs frontend typecheck/build on pull requests.

Important current limitations:

1. A user belongs to exactly one organisation; there is no organisation membership or active-organisation model.
2. Buyer identity is currently represented in shipment metadata and share-link recipient fields, not a first-class buyer organisation with persistent supplier relationships.
3. The buyer-facing route is public marketing content; it is not a protected operational dashboard.
4. Existing private share links are useful compatibility surfaces and should remain operational during the transition.

Do not remove or repurpose existing `organization_id` ownership fields in this project phase.

## 3. Target architecture

### 3.1 Organisation identity and membership

Introduce a multi-organisation foundation without breaking current users:

- Keep `users.organization_id` as the legacy/default organisation during the compatibility period.
- Add `organization_memberships` with user, organisation, organisation-scoped role, status, invitation metadata, created/updated timestamps and uniqueness on (user_id, organization_id).
- Backfill one active membership for every existing user from `users.organization_id`, preserving the current role.
- Keep current authentication responses and legacy role/permission behaviour valid. Add optional membership/active-organisation fields only after API contract tests cover old clients.
- Do not allow a client-supplied organisation ID to grant access. Membership selection must be checked server-side on every request.
- Avoid silently changing existing single-organisation users into multi-organisation users.

### 3.2 Organisation relationships

Add a relationship model for supplier/buyer collaboration:

- `organization_relationships`: supplier organisation, buyer organisation, relationship status, requested_by, approved_by, timestamps, optional external reference and termination/revocation metadata.
- Define explicit states such as `invited`, `requested`, `active`, `suspended`, and `revoked`; validate transitions in the service layer.
- Enforce uniqueness for a supplier/buyer pair and index both organisation directions.
- Require acceptance by an authorised representative of the receiving organisation before the relationship becomes active.
- Keep relationship records auditable; do not hard-delete historical relationships.

### 3.3 Resource-level access grants

An active relationship must not expose all supplier data by default.

Add explicit, revocable grants (or an equivalent policy-backed access model) scoped to a resource and permission set. Initial scopes should support shipment/declaration evidence and, only when explicitly granted, farm/plot and batch provenance.

- Default deny across organisations.
- Grant the minimum necessary read scopes; no buyer write access to supplier-origin records.
- Check relationship status, grant status, resource ownership and consent restrictions on every read.
- Reuse existing share-link declarations as a separate external-sharing mechanism; do not silently convert bearer links into account-wide access.
- Keep farmer personal data private by default. Buyer views should prefer pseudonymous farmer references and aggregate information unless a valid purpose, consent and explicit grant support disclosure.
- Record grant creation, use, revocation and denied cross-organisation access in the audit trail.

### 3.4 Buyer workspace

Build a buyer workspace as a new authenticated application area:

- Buyer organisation overview and supplier directory (only connected/accepted suppliers).
- Supplier relationship requests and approvals.
- Shipment/evidence portfolio with filters for status, commodity, origin, declared quantity and evidence completeness.
- Shipment detail showing only granted evidence, provenance links, screening outcomes and assessment history.
- Evidence gaps and remediation requests sent to supplier users.
- Buyer DDS reference capture linked to the relevant declaration, retaining current share-link functionality.
- Clear distinctions between supplier-submitted claims, system validation, satellite screening outputs, reviewer decisions and any legal/compliance conclusion.

Do not present a shipment or farm as “EUDR compliant” solely because data or documents exist. Preserve readiness/risk terminology and show provenance, timestamps and limitations.

## 4. Backward-compatible database migration strategy

All schema work is additive first. Use a new Alembic revision after `0007_consent_import_offline`; never rewrite historical revisions or the baseline schema for this feature.

### Migration A — membership foundation

1. Create `organization_memberships` with foreign keys, indexes, uniqueness and status/role constraints.
2. Backfill one membership for each existing user using `users.organization_id` and the existing role.
3. Add indexes needed for user-to-organisation membership lookup.
4. Keep all existing columns, foreign keys and data intact.
5. Make the migration safe to run on the supported existing database path; use idempotent DDL patterns where consistent with the migration history.
6. Validate row counts and role mappings before application code starts depending on memberships.

### Migration B — supplier/buyer relationships

1. Create `organization_relationships` with supplier and buyer foreign keys, status, actor metadata and timestamps.
2. Add pair uniqueness and indexes for both lookup directions.
3. Do not infer or auto-create active relationships from `Shipment.buyer_name` or `shipment_shares.buyer_company`; those are unverified free-text fields.
4. If a later data migration proposes matching existing buyers, stage matches as unverified suggestions requiring human confirmation.

### Migration C — resource grants and remediation

1. Create a resource grant table with organisation relationship, resource type/id, permission scope, grantor, status, expiry/revocation and timestamps.
2. Add an audit-friendly remediation/request table for supplier follow-up.
3. Add foreign keys where the resource type permits; for polymorphic references, validate resource existence and ownership in the service layer.
4. Add indexes for relationship, resource and status queries.
5. Preserve existing share records and their token hashes unchanged.

### Expand/contract release sequence

- **Expand:** deploy additive schema first; old application code must continue to run against it.
- **Dual-read/dual-write:** introduce membership writes while retaining `users.organization_id`; compare membership and legacy ownership for consistency.
- **Switch reads:** move authenticated organisation resolution to membership-aware services behind a feature flag; fall back to the legacy organisation only for users with exactly one valid membership.
- **Enforce:** enable cross-organisation relationship/grant checks after backfill and security tests pass.
- **Contract (later release only):** consider making legacy organisation fields optional or removing duplicated semantics only after all deployed clients and jobs have migrated. This is explicitly out of scope for the first release.

Before production migrations: take a database backup, test upgrade on a recent production-like copy, measure lock time, and define a tested restore/forward-fix procedure. Avoid destructive downgrades after real relationship/grant data has been written; prefer a forward corrective migration.

## 5. Backend implementation sequence

1. **Architecture and invariants:** document organisation ownership, membership resolution, relationship state machine, resource scopes and consent rules.
2. **Models/schemas/migration A:** add membership model and migration; backfill; add tests for legacy users.
3. **Membership services and API:** expose current memberships and controlled organisation switching only after server-side validation; preserve current auth endpoints and response fields.
4. **Relationship API:** request, list, accept, suspend and revoke supplier/buyer relationships with role/permission checks and audit events.
5. **Grant policy service:** centralise cross-organisation access decisions; do not scatter ad hoc organisation comparisons across route handlers.
6. **Buyer read APIs:** portfolio, supplier, shipment and evidence endpoints using the grant policy service.
7. **Remediation workflow:** create and track evidence requests without mutating supplier-owned source records.
8. **Compatibility adapters:** keep existing shipment share links and DDS reference capture working; add links from authenticated buyer records only where explicitly associated.
9. **Observability:** structured audit events for access grants, relationship transitions, cross-tenant denials and buyer evidence access.

## 6. Frontend implementation sequence

1. Extend shared types and auth/session state with optional membership information while retaining existing `Session` fields.
2. Add organisation/membership switcher only for users who have more than one active membership.
3. Add role-aware navigation groups for Origin and Verify; keep current exporter navigation unchanged for existing accounts.
4. Add buyer onboarding and relationship request/acceptance screens.
5. Add buyer overview, supplier portfolio, shipment detail and remediation request views.
6. Reuse existing map, evidence and status components where appropriate; do not duplicate compliance calculations in the browser.
7. Keep public `/buyers` marketing route and existing `/share/*` route behaviour intact.
8. Add empty, loading, permission-denied, revoked-access and expired-grant states.

## 7. Security and privacy gates

- Every buyer-facing query must be authorised by organisation membership, active relationship, resource grant and resource ownership.
- Never trust organisation IDs, role names, relationship status or resource scope from the browser.
- Prevent insecure direct object references by testing guessed IDs across organisations.
- Deny access when a relationship or grant is suspended, expired or revoked, even if the user has a cached URL.
- Apply farmer consent withdrawal/anonymisation rules to buyer evidence responses.
- Avoid exposing national ID numbers, phone numbers or unnecessary personal details in buyer APIs and evidence exports.
- Audit successful and denied cross-organisation access.
- Ensure cached frontend queries are cleared when the active organisation changes, extending the existing logout/account-switch cache-clearing behaviour.

## 8. Testing and release gates

### Database/migration tests

- Empty database upgrades to head.
- Existing pre-Alembic database is stamped and upgraded by the current migration runner.
- Existing Alembic database at revision 0007 upgrades to head.
- Existing users receive exactly one membership with the same organisation and role.
- Migration preserves farmer, farm, batch, shipment, declaration, share and audit records.
- Re-running deployment does not duplicate memberships or relationships.
- Foreign keys, uniqueness, indexes and rollback/forward-repair behaviour are verified.

### API/security tests

- Existing auth, exporter, field-agent, reviewer, compliance and share-link contract tests remain green.
- One organisation cannot read another organisation's records without an active relationship and explicit grant.
- Buyer A cannot use Buyer B's relationship or grants.
- Supplier users cannot alter buyer-owned relationship decisions.
- Buyers cannot modify supplier-owned farms, batches, shipments or evidence.
- Revocation, expiry, suspension and consent withdrawal deny access immediately.
- Audit trail captures relationship/grant changes and evidence access.

### Frontend/CI

- Existing TypeScript check and production build remain green.
- Buyer routes are protected and do not replace public marketing routes.
- Role-specific navigation and deep links enforce permissions server-side, not only by hiding UI.
- Add migration/security tests to the existing PostGIS-backed CI job.
- Add push CI for the feature branch or rely on required pull-request CI before merge; do not weaken existing checks.

### Release acceptance

- Existing exporter workflows and private share links behave as before.
- All existing database rows remain intact after upgrade.
- A buyer can only see suppliers and resources that have been explicitly connected and granted.
- Cross-tenant negative tests pass.
- No destructive schema change is required for initial rollout.
- Feature flags permit disabling the buyer workspace without rolling back additive schema.

## 9. Suggested delivery milestones

| Milestone | Scope | Exit condition |
|---|---|---|
| M0 — Baseline | Record current API contracts, migration state, test baseline and tenancy invariants | Baseline checks documented and reproducible |
| M1 — Identity foundation | Membership migration, backfill, service and tests | Existing users authenticate unchanged; membership parity verified |
| M2 — Organisation network | Supplier/buyer relationship model, APIs and audit | Relationship lifecycle works with server-side permissions |
| M3 — Controlled evidence | Resource grants and buyer read APIs | Negative cross-tenant tests pass |
| M4 — Buyer workspace | Buyer portfolio, supplier and shipment views | Buyer can navigate only authorised evidence |
| M5 — Remediation and hardening | Evidence requests, privacy review, load/security tests | Release gates pass; rollout/rollback plan approved |

## 10. First implementation slice

The first code change should be **Migration A plus membership compatibility tests**, not the buyer UI. It creates the identity foundation while keeping the current application operational.

Before coding Migration A, inspect all user creation paths (registration, invitation acceptance, Google sign-in, demo seeding and tests) and all organisation-scoped dependencies. Ensure every newly created user receives a membership in the same transaction as the user record. Keep `users.organization_id` authoritative until the membership backfill and parity checks are proven in staging.

## 11. Explicit non-goals for this phase

- No rewrite of the existing exporter application.
- No removal of legacy `organization_id` fields.
- No auto-linking based on buyer names or email domains.
- No automatic sharing of all farms or farmer personal data with buyers.
- No replacement of current private share links.
- No blockchain dependency.
- No AI-generated legal determination or automatic “EUDR compliant” certification.
- No production database migration until a production-like backup/restore rehearsal succeeds.
