#!/usr/bin/env bash
set -euo pipefail

export GIT_CONFIG_COUNT=1
export GIT_CONFIG_KEY_0=maintenance.auto
export GIT_CONFIG_VALUE_0=false

branch="$(git rev-parse --abbrev-ref HEAD)"

git add -A
if ! git diff --cached --quiet; then
  git commit -m "$(date +'%b %d')"
fi

# 未ステージ変更があっても rebase を止めにくくする + 一瞬の waitpid 競合を1回だけ吸収
if ! git -c rebase.autoStash=true pull --rebase origin "$branch"; then
  sleep 1
  git -c rebase.autoStash=true pull --rebase origin "$branch"
fi

git push origin "$branch"
