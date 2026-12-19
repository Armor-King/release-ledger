#!/bin/bash
set -euo pipefail
password=$(python -c 'import secrets; print(secrets.token_hex(24))')
id=$(docker run --rm -d -p 127.0.0.1::5432 -e POSTGRES_PASSWORD="$password" postgres:16-alpine)
trap 'docker stop "$id" >/dev/null' EXIT
for attempt in {1..30}; do
    if docker exec "$id" pg_isready -h 127.0.0.1 -U postgres >/dev/null; then break; fi
    sleep 1
done
export TEST_LEDGER_DB="postgresql://postgres:$password@$(docker port "$id" 5432/tcp)/postgres"
python -m unittest -v
