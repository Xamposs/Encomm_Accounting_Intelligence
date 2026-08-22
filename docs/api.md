# API — ENCOMM Accounting Intelligence

Base: `http://localhost:8000` (dev). Versioned surface: `/api/v1`.

## Phase 1 endpoints (implemented)

| Method | Path                | Purpose                                   | Response |
|--------|---------------------|-------------------------------------------|----------|
| GET    | `/health`           | Process liveness (no dependencies)        | `{status, service, version}` |
| GET    | `/api/v1/health`    | API + PostgreSQL + Redis deep check       | `{status: ok\|degraded, version, checks{api, postgresql, redis}}` |
| POST   | `/api/v1/auth/login`| Auth skeleton — declared, NOT implemented | `501` `{error:{code,message}}` |
| GET    | `/api/v1/auth/me`   | Auth skeleton — declared, NOT implemented | `501` `{error:{code,message}}` |
| GET    | `/docs`             | OpenAPI interactive docs (Swagger UI)     | HTML |

The deep health check always answers HTTP 200 so callers read the structured
`status` field; failure messages are generic (details go to logs only).

## Error contract (`packages/shared`)

```json
{ "error": { "code": "not_implemented", "message": "…", "details": null } }
```

Stable codes: `validation_error`, `not_found`, `conflict`, `unauthorized`,
`forbidden`, `rate_limited`, `not_implemented`, `internal`.

## Planned endpoints (blueprint §21)

Auth (login/logout/me), companies CRUD + digital-twin + financial-summary,
invoices, findings (+PATCH), reconciliation, pre-audit, AI query/explain/
summarize, imports (CSV), dashboard summary/risk-distribution/recent-findings.

## SDK

`packages/sdk` (TypeScript) mirrors the health contract; `apps/web` consumes
it through `@encomm/sdk`. Web → API calls are CORS-allowlisted
(`ENCOMM_CORS_ORIGINS`) and go to `NEXT_PUBLIC_API_BASE_URL`.