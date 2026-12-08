#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
port="${PCAONLINE_TEST_PORT:-8787}"
capsule="${1:-.release}"
scratch="$(mktemp -d)"
log="$scratch/wrangler.log"
bash infra/preview.sh --kit "$capsule" --porta "$port" >"$log" 2>&1 &
pid=$!
cleanup() {
  kill "$pid" 2>/dev/null || true
  wait "$pid" 2>/dev/null || true
  rm -rf "$scratch"
}
trap cleanup EXIT
if ! node infra/smoke.mjs local "http://127.0.0.1:$port" "$capsule"; then
  cat "$log" >&2
  exit 1
fi
kill -0 "$pid"
