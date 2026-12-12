#!/usr/bin/env bash
# Pre-flight gate — everything that must be green before a deploy or a push.
# Run standalone any time: ./scripts/check.sh
set -euo pipefail
cd "$(dirname "$0")/.."

echo "▶ API tests"
(cd apps/api && uv run pytest -x -q)

echo "▶ Python SDK tests"
(cd sdks/python && uv run --with pytest python -m pytest tests -q)

echo "▶ JS SDK tests"
(cd sdks/js && node --test "test/**/*.test.mjs")

echo "▶ Frontend typechecks"
pnpm install --frozen-lockfile --silent
for app in site console capture widget; do
  echo "  · $app"
  (cd "apps/$app" && pnpm exec tsc --noEmit)
done

echo "✓ all checks green"
