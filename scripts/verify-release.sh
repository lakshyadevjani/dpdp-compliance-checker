#!/usr/bin/env bash
# Shared release verification for GitHub Actions and Jenkins.
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose build
docker compose run --rm backend python -m pytest -q tests
docker compose run --rm --no-deps frontend npm run build
# Run real model through the production service with a 512 MiB memory ceiling.
image="dpdp-review-backend:local"
name="dpdp-release-$$"
# Test-only credentials generated at runtime; no production secrets.
eval "$(python3 - <<'PY'
import secrets,hashlib
p=secrets.token_hex(24)
s=secrets.token_hex(16)
print("TEST_PASSWORD="+p)
print("TEST_HASH="+s+":"+hashlib.scrypt(p.encode(),salt=s.encode(),n=16384,r=8,p=1,dklen=64).hex())
PY
)"
cleanup() {
  docker logs "$name" 2>/dev/null | tail -n 20 || true
  docker rm -f "$name" >/dev/null 2>&1 || true
}
trap cleanup EXIT
docker run -d --name "$name" --memory 512m --memory-swap 512m -p 127.0.0.1::8000 \
  -e DPDP_MODE=production -e DPDP_FRONTEND_DIR=/app/frontend \
  -e DPDP_ADMIN_USERNAME=release-check -e DPDP_ADMIN_PASSWORD_HASH="$TEST_HASH" \
  -e DPDP_ALLOWED_ORIGINS=https://test.invalid -e DPDP_ENABLE_URL_FETCH=false \
  -e DATABASE_URL=sqlite:////app/runtime/release.db -e REPORT_DIR=/app/runtime/reports \
  "$image" >/dev/null
port="$(docker port "$name" 8000/tcp | head -n 1 | awk -F: '{print $NF}')"
DPDP_TEST_PASSWORD="$TEST_PASSWORD" DPDP_TEST_URL="http://127.0.0.1:$port" python3 scripts/verify-http.py
docker stats --no-stream --format '{{.MemUsage}}' "$name"
