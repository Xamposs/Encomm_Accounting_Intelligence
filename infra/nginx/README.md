# Nginx — extension point (NOT active in Phase 1)
#
# Rule: NO production Nginx execution in Phase 1. Files in this directory are
# a blueprint for the reverse-proxy layer that later sits in front of the
# Next.js app and the API on a Linux production host.
#
# Production plan (future phase):
#   - TLS termination (Let's Encrypt)
#   - proxy_pass to the web container (127.0.0.1:3000) and API (127.0.0.1:8000)
#   - security headers, rate limiting, request size limits
#
# Nothing here is referenced by docker-compose.yml.