#!/usr/bin/env bash
set -euo pipefail

backend="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
frontend="$backend/../frontend"
port=8788
kit=""

usage() {
  printf '%s\n' 'Uso: npm run dev -- [--porta PORTA] [--kit PASTA]' \
    'Com --kit, usa o artefato informado; sem --kit, gera a demonstração dos arquivos atuais.'
}

while (($#)); do
  case "$1" in
    --porta|--port)
      if [[ ! "${2:-}" =~ ^[1-9][0-9]{0,4}$ ]] || (( $2 > 65535 )); then
        printf '%s\n' 'Informe uma porta de 1 a 65535.' >&2
        exit 2
      fi
      port="$2"
      shift 2
      ;;
    --kit)
      if [[ ! -d "${2:-}" ]]; then
        printf '%s\n' 'Informe a pasta de um kit de release existente.' >&2
        exit 2
      fi
      kit="$(cd -- "$2" && pwd)"
      shift 2
      ;;
    --help|-h)
      usage
      exit 0
      ;;
    *)
      usage >&2
      exit 2
      ;;
  esac
done

cd "$backend"
if ! command -v node >/dev/null 2>&1; then
  printf 'Instale Node %s para executar a prévia do pcaOnline.\n' "$(<.node-version)" >&2
  exit 1
fi
if [[ ! -x node_modules/.bin/wrangler ]]; then
  printf 'Instale as dependências do backend com: npm --prefix "%s" ci --no-audit --no-fund\n' "$backend" >&2
  exit 1
fi

scratch="$(mktemp -d)"
server_pid=""
cleanup() {
  if [[ -n "$server_pid" ]]; then
    kill "$server_pid" 2>/dev/null || true
    wait "$server_pid" 2>/dev/null || true
  fi
  rm -rf -- "$scratch"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

if [[ -z "$kit" ]]; then
  if [[ ! -f "$frontend/scripts/build.mjs" ]]; then
    printf 'Frontend esperado em "%s". Para usar um kit existente, informe --kit PASTA.\n' "$frontend" >&2
    exit 1
  fi
  kit="$scratch/release"
  node infra/build.mjs
  node "$frontend/scripts/build.mjs"
  node infra/release.mjs pack "$frontend" "$kit" "$(git rev-parse HEAD)" "$(git -C "$frontend" rev-parse HEAD)" >/dev/null
  config="$kit/wrangler-local.json"
  printf '%s\n' 'Demonstração pcaOnline e Guia de PCA gerados a partir dos arquivos atuais. O estudo usa uma matriz sintética fixa.'
else
  node infra/release.mjs verify "$kit" >/dev/null
  config="$kit/wrangler-production.json"
  printf 'Prévia local do kit verificado em "%s", com a configuração de produção.\n' "$kit"
fi

export WRANGLER_SEND_METRICS=false
export XDG_CONFIG_HOME="$scratch/config"
./node_modules/.bin/wrangler dev --local --config "$config" --ip 127.0.0.1 \
  --port "$port" --persist-to "$scratch/state" &
server_pid=$!
wait "$server_pid"
