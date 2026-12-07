#!/usr/bin/env bash
set -euo pipefail
tag="${1:-}"
[[ "$tag" =~ ^pcaonline-v[0-9]+\.[0-9]+\.[0-9]+$ ]] || {
  echo "Tag de release inválida." >&2
  exit 1
}
git show-ref --verify --quiet refs/remotes/origin/main
ref="refs/tags/$tag"
[[ "$(git cat-file -t "$ref")" == "tag" ]] || {
  echo "Use uma tag anotada." >&2
  exit 1
}
sha="$(git rev-parse --verify "$ref^{commit}")"
git merge-base --is-ancestor "$sha" refs/remotes/origin/main || {
  echo "A tag precisa apontar para um commit de main." >&2
  exit 1
}
printf '%s\n' "$sha"
