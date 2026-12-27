#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

pnpm --dir api run generate
if [[ -n "$(git status --porcelain -- api/generated/v2)" ]]; then
  echo 'Generated schemas are out of date. Run pnpm --dir api run generate and commit the results.' >&2
  git status --short -- api/generated/v2
  exit 1
fi
pnpm --dir api exec sh -c 'cd .. && exec taplo check --config data/taplo.toml'
uv run --locked scripts/validate_refs.py
pnpm --dir api run check-data
