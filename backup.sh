#!/usr/bin/env bash
set -euo pipefail

branch="$(git rev-parse --abbrev-ref HEAD)"

git add .
if ! git diff --cached --quiet; then
  git commit -m "$(date +'%b %d')"
fi

git pull --rebase origin "$branch"
git push origin "$branch"
