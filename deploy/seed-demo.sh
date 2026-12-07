#!/bin/sh
# Adds the FAKE demo users (needs SEED_PASSWORD in .env.prod). Never on real data.
set -eu
cd "$(dirname "$0")/.."
docker compose -f compose.prod.yaml --env-file "${ENV_FILE:-.env.prod}" exec -T api python -m scripts.seed
