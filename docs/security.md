# Security — ENCOMM Accounting Intelligence

Phase 1 baseline (blueprint §24). Production hardening follows in later
phases with TLS, secret manager, rate limiting, and security headers.

## Implemented

- **Secrets**: none in source or compose files. Everything comes from
  environment variables / `.env` (`.env` is git-ignored; `.env.example`
  documents safe synthetic defaults).
- **Passwords**: argon2id only (`pwdlib`), never plaintext. The `users`
  table stores `password_hash` exclusively.
- **Multi-tenant isolation**: `tenant_id` on every business record;
  per-tenant uniqueness constraints (`email`, `tax_id`) prevent cross-tenant
  collisions; authorization wiring is planned with the auth phase.
- **Logging**: structured JSON without request bodies, query strings,
  passwords, or business payloads (`app/core/logging.py`).
- **CORS**: explicit allowlist (loopback dev origins) from settings.
- **Port exposure**: PostgreSQL/Redis/MinIO bind to `127.0.0.1` only.
- **Input validation**: Pydantic v2 everywhere (contracts in
  `packages/shared`, schemas in `app/schemas`).
- **Health checks**: failures return generic messages; exception details are
  logged server-side only.
- **Synthetic data only**: `sample-data/` and tests contain fake legal
  entities/tax IDs. Real credentials and personal data never enter the repo.

## Planned (later phases)

JWT/session security, RBAC, immutable audit log, encryption at rest, backup
strategy, rate limiting, security headers, AI privacy controls (local
OpenAI-compatible gateway only; no customer data to third parties), GDPR
retention/deletion and audit-history export.

## AI guardrails (design)

LLM responses must carry `confidence`, `evidence_ids`, and
`requires_human_review`; hallucinated IDs/regulations/evidence are forbidden;
critical external writes stop at human approval (`WAITING_FOR_APPROVAL`).