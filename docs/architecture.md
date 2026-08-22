# Architecture — ENCOMM Accounting Intelligence

## Product position (blueprint §1–§3)

The client's ERP remains the **System of Record**. ENCOMM is a **read-first
intelligence layer** on top: it ingests, normalizes, reconciles, checks,
correlates, and explains accounting data for Greek accounting offices.

Non-negotiable architecture rules:

1. ERP = source of truth; ENCOMM never writes back to an ERP in the MVP.
2. Every external system is reached through an adapter interface
   (`apps/api/app/integrations/protocols.py`).
3. Accounting checks are **deterministic rules**, not LLM prompt logic.
4. The LLM is a reasoning/explanation engine, never a database and never a
   tax engine. The future gateway stays OpenAI-compatible and
   provider-agnostic.
5. Every finding must carry evidence; every risk score must be explainable.
6. Multi-tenancy from day one with `tenant_id` on every business record.

## Phase 1 component diagram (implemented)

```text
 Browser (Greek UI, localhost:3000)
        │  fetch /api/v1/health (CORS allowlist)
        ▼
apps/web  Next.js 15 (App Router, TS, Tailwind) ── @encomm/sdk (typed client)
        │
        ▼  HTTP (localhost:8000)
apps/api  FastAPI (Python 3.12, Pydantic v2)
        ├── /health                      liveness (no deps)
        ├── /api/v1/health               api + postgresql + redis checks
        ├── /api/v1/auth/*               skeleton (501, not implemented)
        ├── SQLAlchemy 2.x async (asyncpg)
        ├── Alembic migrations
        └── structured JSON logs (stdout)
                │
        ┌───────┴────────────────┐
        ▼                       ▼
 PostgreSQL 16 (pgvector image)   Redis 7        MinIO (reserved, unused in Phase 1)
```

## Extension points prepared (not implemented)

- `packages/domain` — roles, statuses, risk bands; future rules/risk constants.
- `packages/shared` — error + pagination contracts for every API layer.
- `apps/api/app/integrations/` — ERP/myDATA adapter Protocols (§9).
- `apps/api/app/rules|risk|agents|audit` — created in later phases; see
  `data-model.md` and `rules.md` for the planned entities.
- `infra/nginx`, `infra/monitoring` — documented placeholders (not active).
- `sample-data/*.csv` — draft import contracts for the Phase 2 importers.

## Decisions

- **Async SQLAlchemy** throughout: FastAPI is async; a single async engine
  avoids thread-pool contention with asyncpg.
- **Enums stored as VARCHAR + CHECK** (`native_enum=False`): simpler Alembic
  revisions and safer evolution than native PostgreSQL enum types.
- **Health endpoint returns 200 with a structured status** (`ok|degraded`)
  so orchestrators and the frontend read state instead of relying on HTTP
  error codes.
- **Hermetic tests**: SQLite in-memory engine + unreachable Redis port keep
  `pytest` deterministic without external services; the real stack (Postgres,
  Redis) is covered by the compose environment and the migration check.
- Docker builds use the repo root as context so the shared Python packages
  install from source into the API image.