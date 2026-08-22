# Data model — ENCOMM Accounting Intelligence

## Conventions (all tables)

- UUID primary keys (Python-side `uuid4` default).
- Timestamps are timezone-aware **UTC** (`timestamptz`); Europe/Athens is the
  display timezone only (see `packages/domain` conventions).
- Every tenant-owned record carries `tenant_id` (FK → `tenants.id`,
  `ON DELETE CASCADE`) and tenant isolation is enforced at every layer.
- Constraint naming follows the SQLAlchemy convention in
  `app/db/base.py` (`pk_/uq_/ix_/fk_/ck_`).
- Enums are stored as VARCHAR; allowed-value validation is enforced by the
  application layer (SQLAlchemy Enum types) — no database-level enum CHECKs,
  which keeps enum evolution cheap.

## Phase 1 tables (migration `0001`)

| Table            | Purpose                          | Key columns |
|------------------|----------------------------------|-------------|
| `tenants`        | accounting office (tenant root)  | `name`, `tax_id` UNIQUE, `country`, `timezone`, `status` |
| `users`          | people inside a tenant           | `tenant_id`, `email` UNIQUE(tenant), `full_name`, `password_hash`, `role`, `is_active`, `last_login_at` |
| `client_companies`| monitored businesses            | `tenant_id`, `external_id`, `tax_id` UNIQUE(tenant), `legal_name`, `activity_codes` (JSONB), `vat_regime`, `risk_level`, `risk_score` (0..100), `audit_readiness_score` |

`password_hash` exclusively holds argon2id password hashes — plaintext is
never stored, logged, or transported.

## Planned tables (later phases, blueprint §7)

Invoices, AccountingTransactions, MyDataRecords, Documents, Findings, Alerts,
AuditRuns, AuditCheckResults, RiskEvents, AuditLog — each with `tenant_id`
(and where relevant `company_id`), `raw_payload` JSONB for external payloads,
and idempotency keys (`source`, `source_external_id`/`mark`/`uid`,
ingest timestamp, checksum, import batch).

## Digital Twin (blueprint §8)

Materialized/computed state over normalized data — NOT a giant isolated
table. Example shape lives in the blueprint (`revenue_ytd`, `documents`,
`reconciliation`, `risk`, `audit_readiness`).

## Risk scoring (blueprint §13)

0–29 healthy · 30–49 attention · 50–74 high · 75–100 critical. Scores are
deterministic, composable, capped at 100, and always explainable per rule.
`packages/domain/encomm_domain/risk.py` owns the bands.