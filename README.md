# ENCOMM Accounting Intelligence

**AI Accounting Digital Twin — MVP foundation (Phase 1).**

The client's ERP remains the **system of record**; ENCOMM is a **read-first
intelligence layer** for Greek accounting offices: it ingests, normalizes,
reconciles, checks, correlates, and explains accounting data — without ever
writing back to the ERP or to ΑΑΔΕ in the MVP.

> ⚠️ **Synthetic-data notice:** all data in this repository (sample-data,
> tests, demo fixtures) is **synthetic demonstration data**. There are **no
> real AADE/myDATA write operations**, no real credentials, and no real
> customer data. Do not commit real data.

## Implemented status (Phase 1 — foundation)

- [x] Monorepo: `apps/api`, `apps/web`, `packages/{domain,shared,sdk}`,
      `infra/{docker,nginx,monitoring}`, `sample-data`, `docs`
- [x] FastAPI backend (Python 3.12+, Pydantic v2, SQLAlchemy 2.x async,
      Alembic) with versioned routing `/api/v1`
- [x] `GET /health` (liveness) and `GET /api/v1/health` (API + PostgreSQL +
      Redis deep checks with structured status)
- [x] Typed settings via environment (`ENCOMM_*`) / `.env`
- [x] Initial schema: `Tenant`, `User`, `ClientCompany` — UUID PKs, UTC
      timestamps, Europe/Athens display tz, roles
      `owner|manager|accountant|reviewer|viewer|system`
- [x] Argon2id password hashing (auth workflow itself is a declared 501
      skeleton — not overbuilt)
- [x] Structured JSON logging without sensitive payloads
- [x] 21 backend tests passing; ruff clean
- [x] Next.js 15 + TypeScript + Tailwind Greek shell
      («Κέντρο Λογιστικής Νοημοσύνης») with the 7 Greek nav sections,
      synthetic-data banner, and live API status indicator
- [x] Docker Compose dev environment: PostgreSQL (pgvector image), Redis,
      MinIO, API, Web — healthchecks, named volumes, secrets only via `.env`
- [x] **Phase 2A — data ingestion & company portfolio:**
      `ImportBatch` / `Invoice` / `MyDataRecord` / `AccountingTransaction`
      models + Alembic migration `0002_ingestion`; tenant-safe CSV import
      pipeline (`POST /api/v1/import/{companies,invoices,mydata,transactions}`)
      with idempotent re-imports and sanitized Greek row errors; deterministic
      synthetic generator (100 companies, 20k invoices, 20k myDATA, 20k
      transactions, ~500 intentional ERP/myDATA discrepancies); tenant-scoped
      company list/detail API (pagination, search, filters, strict sort
      allowlist); Greek portfolio UI at `/companies`; idempotent seed command
      (`uv run python -m app.seed_demo`).
- [ ] Later phases: reconciliation, rules, risk, pre-audit, AI gateway, real
      adapters (see `docs/`)

## Prerequisites

- Docker **with a running engine** (Docker Desktop on Windows)
- Node.js ≥ 18.18 (tested on 22) and npm ≥ 10
- Python 3.12+ for backend dev (the repo uses **uv** to manage it —
  [astral.sh/uv](https://docs.astral.sh/uv))
- Optionally `make` (any POSIX environment); Windows hosts can use the raw
  commands below — every Makefile target has its equivalent here.

## Environment setup

```bash
# 1. Create your local environment file from the template
cp .env.example .env
#    (edit credentials if you want to; the synthetic defaults are fine for dev)

# 2. Root npm workspaces (web + sdk)
npm install

# 3. Backend environment with uv (creates apps/api/.venv with Python 3.12)
cd apps/api
uv sync --extra dev
cd ..
```

## Local startup (without Docker, fast iteration)

Terminal A — backend (http://localhost:8000):

```bash
cd apps/api
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Terminal B — frontend (http://localhost:3000):

```bash
npm run dev:web
```

> Without the compose services running, `/api/v1/health` reports
> `degraded` (PostgreSQL/Redis unavailable) — expected; the UI shows the
> amber "Μερική διαθεσιμότητα" state.

## Docker Compose startup (full stack)

```bash
cp .env.example .env          # first time only
docker compose up -d --build  # builds API + Web images, starts all services
docker compose ps             # watch health: db, redis, minio, api, web
docker compose logs -f api    # backend logs (JSON lines)
```

Stops with `docker compose down` (add `-v` to also delete the named volumes).

## Migrations

```bash
# Against the compose PostgreSQL (from the host, DB exposed on 127.0.0.1:5432)
cd apps/api
uv run alembic upgrade head    # apply all pending revisions
uv run alembic current         # show applied revision
uv run alembic revision --autogenerate -m "describe change"   # new revision
```

The API container also runs `alembic upgrade head` automatically on start.

## Backend tests

```bash
cd apps/api
uv run --extra dev pytest -q          # 21 tests (hermetic: no services needed)
uv run --extra dev ruff check app tests
```

## Frontend lint / type-check

```bash
npm run lint:web          # next lint (ESLint)
npm run typecheck:web     # tsc --noEmit
npm run build:web         # next build (also type-checks and lints)
```

## Service URLs (local dev)

| Service  | URL                                   | Notes |
|----------|---------------------------------------|-------|
| Web UI   | http://localhost:3000                 | Greek shell + API status + portfolio |
| Portfolio | http://localhost:3000/companies       | εταιρικό χαρτοφυλάκιο (προβολή) |
| API      | http://localhost:8000                 | JSON |
| API docs | http://localhost:8000/docs            | Swagger UI (OpenAPI) |
| Health   | http://localhost:8000/api/v1/health   | api / postgresql / redis |
| PostgreSQL | localhost:5432 (loopback only)      | creds from `.env` |
| Redis    | localhost:6379 (loopback only)        | no auth in dev |
| MinIO    | http://localhost:9001 (console)       | reserved for later phases |

## Phase 2A — synthetic demo data & portfolio

All demo data is **synthetic** (English identifiers, Greek display text;
blueprint §28). The generator + a small fixture are committed; the 60k-row
dataset is generated locally and is git-ignored.

### 1. Generate the dataset (no DB required)

```bash
cd apps/api
uv run python -m app.synthetic --seed 20260822          # full: 100 / 20k / 20k / 20k
uv run python -m app.synthetic --seed 20260822 --scale small   # quick fixture
# writes sample-data/generated/{companies,invoices,mydata_records,transactions}.csv
# plus manifest.json (row counts + the ~500 intentional discrepancies)
```

### 2. Apply migrations

```bash
cd apps/api
uv run alembic upgrade head        # against ENCOMM_DATABASE_URL
# the API container also runs `alembic upgrade head` automatically on start
```

### 3. Start the full stack

```bash
cp .env.example .env               # first time only; then set values as needed
docker compose up -d --build
docker compose ps                  # db, redis, minio, api, web all healthy
```

### 4. Seed the database (tenant + users + data)

```bash
cd apps/api
uv run python -m app.seed_demo     # creates tenant + 5 users, generates if absent,
                                   # imports through the same services as the API
# then copy the printed UUID into .env:
#   ENCOMM_DEV_TENANT_ID=<uuid>
docker compose up -d api           # let the API resolve the demo tenant
```

The seed prints a Greek summary (εισαχθέντα / απορριφθέντα per file plus the
programmed discrepancy counts).

### 5. Open the company portfolio

Browse to http://localhost:3000/companies — Greek table with search, status and
risk filters, server-side pagination and el-GR date formatting. The UI talks to
the API through `@encomm/sdk`; the demo tenant is resolved from
`ENCOMM_DEV_TENANT_ID` (development only — the resolver fails closed in
production).

### 6. Re-run the seed safely

The seed is idempotent: re-running it imports **0 new rows** (per-tenant unique
keys + per-file checksums) and never regenerates an existing dataset. Safe to
run any time.

### 7. Reset only the local development database (⚠️ DESTRUCTIVE)

This deletes **all** local development data in the compose named volumes —
synthetic demo data only, but there is no undo:

```bash
docker compose down -v            # ⚠️ removes pgdata/redisdata/miniodata volumes
docker compose up -d --build      # fresh DB + migrations on API start
rm -rf sample-data/generated      # optional: drop the generated CSVs too
cd apps/api && uv run python -m app.seed_demo   # re-seed the demo
```

Volumes are never deleted automatically; the destructive command is always
explicit.

## Phase 3A — Reconciliation, Findings & Risk

### What was added

- **Migration `0003_domain_reconciliation`** — five domain tables:
  `rules`, `reconciliation_runs`, `reconciliation_results`, `findings`,
  `risk_events`. It also seeds the initial **versioned rule pack** (v1).
- **Deterministic reconciliation engine** (blueprint §11) with **matching
  precedence**: exact **MARK** → exact **UID** (when MARK is absent) → strict
  **composite** fallback (tax IDs either direction + issue date + net/VAT/gross
  within tolerance; only the ERP invoice's OWN company) → `manual_review` on
  ambiguity → `missing_in_mydata`. A unique cross-company MARK/UID conflict
  inside a tenant becomes `manual_review` with grounded evidence (never a
  silent match); tenant-wide duplicate MARK groups resolve deterministically
  (the canonical row is amount-consistent with the shared myDATA record).
- **Versioned rules** (Python logic in `app/rules/registry.py`; the DB stores
  metadata + JSON config only — no stored expressions are ever executed):

  | Code | Rule | Severity | Default tolerance |
  |------|------|----------|-------------------|
  | RECON-001 | ERP invoice missing from myDATA | HIGH | — |
  | RECON-002 | myDATA record missing from ERP | HIGH | — |
  | RECON-003 | Amount mismatch | HIGH | amount 0.00 |
  | VAT-002 | VAT mismatch | HIGH | vat 0.00 |
  | CLASS-001 | Classification mismatch | MEDIUM | — |
  | DUP-001 | Suspected duplicate ERP invoice | HIGH | — |

  Tolerance config is JSON-encoded decimal strings; strict (0.00) by default.
- **Risk engine** — deterministic, explainable, clamps 0–100:
  `critical +20, high +10, medium +4, low +1`, plus **+5** when ≥ 3 independent
  finding categories are open. Bands: 0–29 healthy, 30–49 attention, 50–74
  high, 75–100 critical. A `RiskEvent` is persisted **only** when the score or
  level changes.
  > ⚠️ The Δείκτης Προσοχής (risk score) measures the **human attention a
  > file needs** based on available data — it is **not** a tax violation
  > indicator and never a legal conclusion.
- **Findings** — idempotent by `sha256(tenant|company|rule|evidence-key)`
  fingerprint: repeated runs never duplicate findings, and stale open/reviewed
  findings are auto-resolved when the evidence no longer exists. Every finding
  carries real evidence IDs (ERP invoice / myDATA record).
- **Digital Twin** — computed endpoint, not a giant table: identity,
  period-aware financial totals (revenue/expenses/returns/VAT, EUR, two
  decimals), latest reconciliation counters, risk breakdown, audit readiness
  ("unavailable" until Pre-Audit exists).
- **API** — `POST /companies/{id}/reconcile`,
  `GET /companies/{id}/reconciliation`, `GET /findings` (+filter/sort
  allowlist), evidence drill-down `GET /invoices/{id}` and
  `GET /mydata-records/{id}` — all tenant-scoped with cross-tenant 404.
- **Frontend** — clickable portfolio rows; new **client detail page
  `/companies/[id]`** (Greek) with tabs Επισκόπηση / Οικονομικά στοιχεία /
  Παραστατικά / Αντιπαραβολή / Ευρήματα, real evidence IDs with drill-down,
  Audit Readiness "Δεν έχει υπολογιστεί ακόμη", and the **"Εκτέλεση
  Αντιπαραβολής"** button (disables while running, Greek progress/errors,
  refreshes twin + results + findings after success).
- **CLI commands** (from `apps/api`):

  ```bash
  # Safe, non-destructive risk-baseline normalization (before first
  # reconciliation of legacy imported data):
  uv run python -m app.reset_risk_baseline                 # whole demo tenant
  uv run python -m app.reset_risk_baseline --tenant <uuid>
  uv run python -m app.reset_risk_baseline --company <uuid>

  # Tenant-wide deterministic reconciliation + manifest comparison:
  uv run python -m app.reconcile_tenant                    # demo tenant
  uv run python -m app.reconcile_tenant --tenant <uuid>
  uv run python -m app.reconcile_tenant --limit 10
  uv run python -m app.reconcile_tenant --manifest <path-to-manifest.json>
  ```
  The default manifest (`sample-data/generated/manifest.json`) is resolved
  from the module path, so the command works identically from the repo root,
  from `apps/api`, and in the API container.
- **Idempotency behavior** — re-running reconciliation: creates **0
  duplicate findings**, resolves stale ones, keeps counters identical (e.g.
  the known 100-company dataset always reports `75/125/90/90/70/50` vs the
  manifest), leaves risk scores stable, and writes `RiskEvent` rows only for
  genuine score changes. **Do not** modify `manifest.json` to hide engine
  mismatches — fix the engine.
- **Tests** — 98 tests covering matching, deduplication, composite
  fallback, cross-company ownership safety, stale-finding resolution, risk
  gating/clamping/bonuses, small-dataset zero-rejection imports, manifest
  parity, and cross-tenant 404 (full suite: `uv run --extra dev pytest -q`).

## Troubleshooting

- **`docker compose up` fails with "set X in .env"** → create `.env` from
  `.env.example` first.
- **Web shows "Ο διακομιστής API δεν είναι προσβάσιμος"** → start the
  backend (`make api` or compose); check CORS origins in `.env`
  (`ENCOMM_CORS_ORIGINS` must include the origin you browse from).
- **`uv sync` can't find Python 3.12** → `uv python install 3.12`.
- **`@encomm/sdk` not found during build** → run `npm install` at the repo
  root (postinstall builds the SDK), or `npm run build:sdk`.
- **Ports already in use** → stop the conflicting service or change the
  mapped ports in `docker-compose.yml` / dev commands.
- **Health shows `degraded` with PostgreSQL failing** → `docker compose up -d db`
  then `docker compose restart api`; confirm `ENCOMM_DATABASE_URL` matches
  the compose database.

## Makefile

`make help` lists targets (`env`, `docker-up`, `docker-down`, `api`, `web`,
`migrate`, `test`, `lint`, `typecheck`, `build`). Requires `make`; the
commands are the same as the ones above.

## License / data ownership

ENCOMM platform code is ENCOMM IP. Customer data belongs to the customer.
See `docs/security.md`, `docs/development-rules.md` (permanent project rules) and
`AGENTS.md` for the operating rules.