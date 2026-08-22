# Monitoring — extension point (NOT active in Phase 1)
#
# Blueprint intent (§Observability): OpenTelemetry, Prometheus, Grafana,
# Sentry. Phase 1 deliberately ships NO monitoring services to keep the
# development stack lean. When added, they must live behind a separate compose
# override (e.g. `docker compose -f docker-compose.yml -f
# infra/monitoring/compose.monitoring.yml up`) so they never pollute the core
# development environment.
#
# Existing hooks already prepared in the codebase:
#   - structured JSON logs on stdout (apps/api/app/core/logging.py)
#   - /health and /api/v1/health endpoints for uptime/readiness probes