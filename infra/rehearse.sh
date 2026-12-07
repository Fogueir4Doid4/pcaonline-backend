#!/usr/bin/env bash
# Builds, checks release integrity and runs only local Cloudflare commands.
set -euo pipefail
cd "$(dirname "$0")/.."
frontend="$(realpath "${1:-../frontend}")"
backend_sha="$(git rev-parse HEAD)"
frontend_sha="$(git -C "$frontend" rev-parse HEAD)"
export WRANGLER_SEND_METRICS=false
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME_PCAONLINE:-$PWD/.wrangler/config}"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
kit="$scratch/release"

npm test
npm --prefix "$frontend" test
node infra/release.mjs pack "$frontend" "$kit" "$backend_sha" "$frontend_sha"
node infra/release.mjs verify "$kit" "$backend_sha" "$frontend_sha"
for target in local staging production; do
  ./node_modules/.bin/wrangler deploy --dry-run --config "$kit/wrangler-$target.json" --outdir "$scratch/$target"
  cmp "$kit/code/worker.mjs" "$scratch/$target/worker.mjs"
done
bash infra/local-check.sh "$kit"
node infra/release.mjs verify "$kit" "$backend_sha" "$frontend_sha" >/dev/null

cp -R "$kit" "$scratch/alterado"
printf '\n' >> "$scratch/alterado/public/app.mjs"
if node infra/release.mjs verify "$scratch/alterado" >"$scratch/verify.log" 2>&1; then
  echo "Kit alterado foi aceito." >&2
  exit 1
fi
if ! grep -Fq 'SHA-256 divergente: public/app.mjs' "$scratch/verify.log"; then
  cat "$scratch/verify.log" >&2
  exit 1
fi

# Prova de referência elegível sem criar/remover tags nos repositórios de trabalho.
git init --quiet --initial-branch=main "$scratch/git"
git -C "$scratch/git" -c user.name=pcaOnline -c user.email=local@pcaonline.invalid commit --quiet --allow-empty -m base
sha="$(git -C "$scratch/git" rev-parse HEAD)"
git -C "$scratch/git" update-ref refs/remotes/origin/main "$sha"
git -C "$scratch/git" -c user.name=pcaOnline -c user.email=local@pcaonline.invalid tag -a pcaonline-v0.0.1 -m teste
ref_check="$PWD/infra/release-ref.sh"
test "$(cd "$scratch/git" && bash "$ref_check" pcaonline-v0.0.1)" = "$sha"
git -C "$scratch/git" tag pcaonline-v0.0.2
if (cd "$scratch/git" && bash "$ref_check" pcaonline-v0.0.2 >/dev/null 2>&1); then
  echo "Tag leve foi aceita." >&2
  exit 1
fi
echo "Ensaio de release concluído. Kit adulterado e tag leve recusados."
