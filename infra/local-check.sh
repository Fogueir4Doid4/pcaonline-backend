#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export WRANGLER_SEND_METRICS=false
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME_LOCAL_CHECK:-$PWD/.wrangler/config}"
port="${PCAONLINE_TEST_PORT:-8787}"
capsule="${1:-.release}"
scratch="$(mktemp -d)"
log="$scratch/wrangler.log"
./node_modules/.bin/wrangler dev --config "$capsule/wrangler-local.json" --ip 127.0.0.1 --port "$port" \
  --persist-to "$scratch/state" >"$log" 2>&1 &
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
